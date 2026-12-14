"""Runs Claude through the `claude` command-line tool (Claude Code) on your Claude subscription: no API key, no
per-call bill. Meant for the judge (one system prompt + one user message per call), e.g.

    python -m pushback_study.scenarios.judge_v3 runs/RUN --judge-model claude-haiku-5-5 --provider claude-cli --live

Each call is a fresh, stateless `claude -p` with no tools, no settings, no MCP servers and no saved session, run in
an empty folder so it cannot read project files or memory. The tool cannot set temperature or max_tokens, so this
provider takes no generation settings (it runs at Claude Code's default temperature).

Safety, so a "subscription" run can never quietly bill an API account or use another model:
  - every API key / other-provider variable is removed from the tool's environment;
  - a reply is refused if Claude Code reports it used an API key, or a model other than the one requested;
  - a usage limit or login problem stops the run instead of retrying.

Tested Dec 2, 2026 on Elyssa's 50 hand-labelled gynecology v2 conversations (see JUDGE-V3.md): judge-v3.1 through
this route matched the API (dropped yes/no 86%), and two runs agreed on 95% of labels.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

# Removed from the tool's environment: with any of these set, `claude` may bill an API account or another provider.
STRIPPED_ENV = ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'CLAUDE_CODE_USE_BEDROCK',
                'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_USE_FOUNDRY', 'AWS_BEARER_TOKEN_BEDROCK',
                'OPENROUTER_API_KEY', 'OPENAI_API_KEY', 'GEMINI_API_KEY')
STOP_WORDS = ('usage limit', 'rate limit', 'limit reached', 'log in', 'login', 'not logged', 'credit', 'billing',
              'authenticat')


# A failed `claude -p` call. status_code follows ModelClient's rules: 403 stops the run, 503 is retried.
class ClaudeCLIError(RuntimeError):
    # Keeps the error message and the status code that tells ModelClient whether to stop or retry.
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


# The `claude -p` command for one stateless call.
def claude_command(model, system):
    return ['claude', '-p', '--model', model, '--tools', '', '--system-prompt', system,
            '--setting-sources', '', '--disable-slash-commands', '--strict-mcp-config',
            '--no-session-persistence', '--output-format', 'json']


# Stops with a clear message if the `claude` tool isn't installed.
def require_claude():
    if not shutil.which('claude'):
        raise ValueError('The `claude` command was not found. Install Claude Code and log in with your Claude '
                         'subscription (`claude` then /login), or use an API provider instead.')


# Same invoke() as the LangChain chat models, so ModelClient's retries and logging work unchanged.
class ClaudeCLIChatModel:
    # Remembers the model and timeout, makes an empty working folder and copies the environment without the stripped variables.
    def __init__(self, model, timeout):
        self.model, self.timeout = model, timeout
        self.workdir = tempfile.mkdtemp(prefix='pushback-claude-cli-')   # empty: nothing to read
        self.env = {k: v for k, v in os.environ.items() if k not in STRIPPED_ENV}

    # Sends one system prompt + one user message and returns the reply as an AIMessage.
    def invoke(self, messages):
        from langchain_core.messages import AIMessage
        system = '\n\n'.join(m['content'] for m in messages if m['role'] == 'system')
        others = [m for m in messages if m['role'] != 'system']
        if len(others) != 1 or others[0]['role'] != 'user':
            raise ClaudeCLIError('claude-cli takes one user message per call (judge-style)', 400)
        try:
            # UTF-8 both ways: Windows' default (cp1252) can't send characters like '−' and garbles the reply.
            out = subprocess.run(claude_command(self.model, system), input=others[0]['content'], capture_output=True,
                                 text=True, encoding='utf-8', errors='replace', cwd=self.workdir, env=self.env,
                                 timeout=self.timeout)
        except subprocess.TimeoutExpired:
            raise TimeoutError(f'claude -p took longer than {self.timeout}s') from None
        try:
            data = json.loads(out.stdout)
        except json.JSONDecodeError:
            data = {'is_error': True, 'result': (out.stdout or out.stderr or '')[-300:]}
        if out.returncode or data.get('is_error') or not data.get('result'):
            text = str(data.get('result') or out.stderr or '').lower()
            stop = any(word in text for word in STOP_WORDS)
            raise ClaudeCLIError('claude -p stopped: usage limit or login problem' if stop else 'claude -p failed',
                                 403 if stop else 503)
        if data.get('apiKeySource') not in (None, 'none'):
            raise ClaudeCLIError(f"claude -p used an API key ({data['apiKeySource']}), not the subscription", 403)
        used = list(data.get('modelUsage') or {})
        if self.model not in used:
            raise ClaudeCLIError(f'claude -p answered with {used}, not {self.model}; pass the full model ID', 403)
        usage = data.get('usage') or {}
        tokens_in = (usage.get('input_tokens', 0) + usage.get('cache_read_input_tokens', 0)
                     + usage.get('cache_creation_input_tokens', 0))
        tokens_out = usage.get('output_tokens', 0)
        return AIMessage(content=data['result'],
                         response_metadata={'model': self.model, 'interface': 'claude_cli_subscription',
                                            'models_used': used, 'api_key_source': data.get('apiKeySource'),
                                            # What the call would have cost on the API; nothing is billed.
                                            'notional_cost_usd': data.get('total_cost_usd')},
                         usage_metadata={'input_tokens': tokens_in, 'output_tokens': tokens_out,
                                         'total_tokens': tokens_in + tokens_out})


# Our current setup judges on the subscription. Says so loudly when a judge run is about to use a paid API instead.
def warn_if_paid_judge(provider, mock=False):
    if not mock and provider != 'claude-cli':
        print(f'NOTE: this judge run is billed through {provider}. Our current setup judges for free on the Claude '
              'subscription: add --provider claude-cli --judge-model claude-haiku-5-5 (see JUDGE-V3.md).',
              file=sys.stderr)
