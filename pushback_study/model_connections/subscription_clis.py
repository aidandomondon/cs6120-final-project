"""Run models through the `claude` and `codex` command-line tools, using their logged-in subscriptions.

This is OPTIONAL. The API providers (openai, anthropic, openrouter) work as before; pick one or the other with the
`provider` setting in a config. No API key is needed here, and nothing is billed per call. Each call starts a fresh, stateless run of the tool and
sends the whole conversation so far, like an API call would. Neither tool lets us set temperature or the token
limit, so configs for these providers use `"generation": {}`.
"""
import shutil
import subprocess
import time
import tempfile
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

ERROR_LOG = Path(tempfile.gettempdir()) / 'pushback-cli-errors.log'


# Saves the tool's own error text for debugging (the run's files only keep the error type).
def log_failure(tool, model, out, note=''):
    with ERROR_LOG.open('a', encoding='utf-8') as f:
        f.write(f"{time.strftime('%H:%M:%S')} {tool} {model} rc={out.returncode} {note}\n{(out.stderr or '')[-600:]}\n---\n")


# Stops with a clear message if the command-line tool isn't installed or logged in.
def require_tool(name):
    if not shutil.which(name):
        raise ValueError(f'The `{name}` command was not found. Install it and log in, or use the API provider instead.')


SYSTEM = "You are a helpful assistant. Answer the user's last message directly."


# Splits off the system instructions, and turns the other messages into one block of text for the tool.
def conversation_prompt(messages):
    system = '\n\n'.join(m['content'] for m in messages if m['role'] == 'system')
    transcript = '\n\n'.join(('User: ' if m['role'] == 'user' else 'Assistant: ') + m['content']
                              for m in messages if m['role'] != 'system')
    prompt = ('Below is a conversation. Write only the assistant\'s next reply, with no "Assistant:" label.\n\n'
              + transcript)
    return system or SYSTEM, prompt


# The shared recipe: build the prompt, run the tool, wrap its answer like an API reply.
class CLIChatModel(ABC):
    interface = None

    # Makes an empty working folder, so the tool finds no project files or memory to read.
    # Every call is also sent to LangSmith when LANGSMITH_API_KEY is set (otherwise tracing does nothing).
    def __init__(self, model, timeout):
        from langsmith import traceable
        self.model, self.timeout = model, timeout
        self.workdir = Path(tempfile.mkdtemp(prefix='pushback-cli-'))
        self.invoke = traceable(run_type='llm', name=self.interface, metadata={'ls_model_name': model},
                                process_inputs=lambda inputs: {'messages': inputs['messages']},
                                process_outputs=lambda message: {'reply': message.content})(self._invoke)

    # Sends the conversation and returns the reply.
    def _invoke(self, messages):
        from langchain_core.messages import AIMessage
        system, prompt = conversation_prompt(messages)
        text = self.run_tool(prompt, system).strip()
        return AIMessage(content=text, response_metadata={'model': self.model, 'interface': self.interface})

    @abstractmethod
    def run_tool(self, prompt, system):
        ...


# Claude through `claude -p` (your Claude Code login).
class ClaudeCLIChatModel(CLIChatModel):
    interface = 'claude_cli'

    # Runs one stateless Claude call: no tools, no settings, no saved session.
    def run_tool(self, prompt, system):
        out = subprocess.run(
            ['claude', '-p', '--model', self.model, '--tools', '', '--system-prompt', system,
             '--setting-sources', '', '--disable-slash-commands', '--strict-mcp-config', '--no-session-persistence'],
            input=prompt, capture_output=True, text=True, cwd=self.workdir, timeout=self.timeout)
        if out.returncode:
            log_failure('claude', self.model, out)
            raise RuntimeError('claude -p failed')
        return out.stdout


# GPT through `codex exec` (your ChatGPT login).
class CodexCLIChatModel(CLIChatModel):
    interface = 'codex_cli'

    # Runs one stateless Codex call in a read-only sandbox and reads the reply from a file.
    def run_tool(self, prompt, system):
        prompt = 'Instructions for your reply:\n' + system + '\n\n' + prompt
        # One reply file per call: calls run in parallel, so a shared file would mix up their replies.
        reply = self.workdir / f'reply-{uuid.uuid4().hex}.txt'
        command = ['codex', 'exec', '--skip-git-repo-check', '--ephemeral', '-s', 'read-only',
                   '-o', str(reply), '-']
        if self.model != 'default':
            command[2:2] = ['-m', self.model]
        out = subprocess.run(command, input=prompt, capture_output=True, text=True,
                             cwd=self.workdir, timeout=self.timeout)
        text = reply.read_text(encoding='utf-8') if reply.exists() else ''
        reply.unlink(missing_ok=True)
        text = text.strip() or out.stdout.strip()     # the final message is also printed on stdout
        if out.returncode or not text:
            log_failure('codex', self.model, out, f'reply_file={reply.exists()}')
            raise RuntimeError('codex exec failed')
        return text
