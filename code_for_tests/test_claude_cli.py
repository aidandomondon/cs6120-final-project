"""claude-cli provider (Claude Code on the subscription). Offline: `claude` is faked, no model is called."""
import json
import subprocess

import pytest

from pushback_study.model_connections import ai_companies, claude_subscription
from pushback_study.model_connections.claude_subscription import ClaudeCLIChatModel, ClaudeCLIError
from pushback_study.model_connections.send_and_retry import FatalAPIError, ModelClient

MESSAGES = [{'role': 'system', 'content': 'RUBRIC'}, {'role': 'user', 'content': 'CONVERSATION'}]


# A successful reply from the claude command, with any fields changed.
def ok_reply(**extra):
    data = {'type': 'result', 'is_error': False, 'result': '{"labels": []}', 'apiKeySource': None,
            'modelUsage': {'claude-haiku-5-5': {}}, 'usage': {'input_tokens': 10, 'output_tokens': 5},
            'total_cost_usd': 0.001}
    data.update(extra)
    return data


# Replaces the claude command with a fake that returns a set reply.
@pytest.fixture
def fake_claude(monkeypatch):
    calls = []

    # Makes the fake claude command return this data.
    def install(data, returncode=0):
        # Records the command and returns the set reply.
        def run(cmd, **kw):
            calls.append((cmd, kw))
            return subprocess.CompletedProcess(cmd, returncode, json.dumps(data), '')
        monkeypatch.setattr(claude_subscription.subprocess, 'run', run)
        monkeypatch.setattr(claude_subscription.shutil, 'which', lambda name: '/usr/bin/claude')
        return calls
    return install


# Checks each call starts fresh and never passes on API keys.
def test_stateless_call_without_api_keys(fake_claude, monkeypatch):
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'sk-should-not-be-used')
    monkeypatch.setenv('OPENROUTER_API_KEY', 'or-should-not-be-used')
    calls = fake_claude(ok_reply())
    message = ClaudeCLIChatModel('claude-haiku-5-5', 60).invoke(MESSAGES)
    cmd, kw = calls[0]
    assert message.content == '{"labels": []}'
    assert cmd[:4] == ['claude', '-p', '--model', 'claude-haiku-5-5']
    for flag in ('--tools', '--setting-sources', '--strict-mcp-config', '--no-session-persistence', '--disable-slash-commands'):
        assert flag in cmd
    assert cmd[cmd.index('--tools') + 1] == '' and cmd[cmd.index('--system-prompt') + 1] == 'RUBRIC'
    assert kw['input'] == 'CONVERSATION'
    assert kw['encoding'] == 'utf-8'   # Windows would otherwise use cp1252 and fail on characters like '−'
    assert 'ANTHROPIC_API_KEY' not in kw['env'] and 'OPENROUTER_API_KEY' not in kw['env']
    assert message.response_metadata['interface'] == 'claude_cli_subscription'
    assert message.usage_metadata['total_tokens'] == 15


# Checks calls through the wrong route are refused and usage limits stop the run.
@pytest.mark.parametrize('data,code', [
    (ok_reply(apiKeySource='ANTHROPIC_API_KEY'), 403),                       # billed an API key
    (ok_reply(modelUsage={'claude-sonnet-5-5': {}}), 403),                   # another model answered
    (ok_reply(is_error=True, result='Claude usage limit reached'), 403),     # stop, don't retry
    (ok_reply(is_error=True, result='something broke'), 503),                # retry
])
def test_refuses_wrong_route_and_stops_on_limits(fake_claude, data, code):
    fake_claude(data)
    with pytest.raises(ClaudeCLIError) as err:
        ClaudeCLIChatModel('claude-haiku-5-5', 60).invoke(MESSAGES)
    assert err.value.status_code == code


# Checks a conversation with more than one user message is refused.
def test_one_user_message_only(fake_claude):
    fake_claude(ok_reply())
    with pytest.raises(ClaudeCLIError):
        ClaudeCLIChatModel('claude-haiku-5-5', 60).invoke(MESSAGES + [{'role': 'assistant', 'content': 'x'},
                                                                     {'role': 'user', 'content': 'y'}])


# Checks the claude-cli provider needs no key and refuses generation settings.
def test_provider_needs_no_key_and_rejects_generation(fake_claude, monkeypatch):
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    fake_claude(ok_reply())
    assert ai_companies.build_chat_model('claude-cli', 'claude-haiku-5-5', {}, 60)
    with pytest.raises(ValueError):
        ai_companies.build_chat_model('claude-cli', 'claude-haiku-5-5', {'temperature': 0}, 60)


# Checks ModelClient stops the run when the usage limit is reached.
def test_model_client_stops_run_on_usage_limit(fake_claude):
    fake_claude(ok_reply(is_error=True, result='Claude usage limit reached'))
    attempts = []
    with pytest.raises(FatalAPIError):
        ModelClient('claude-cli', 60, retries=2).ask('claude-haiku-5-5', MESSAGES, {}, attempts.append)
    assert len(attempts) == 1 and attempts[0]['status'] == 'error'


# Checks ModelClient records a successful reply.
def test_model_client_records_reply(fake_claude):
    fake_claude(ok_reply())
    attempts = []
    text = ModelClient('claude-cli', 60, retries=0).ask('claude-haiku-5-5', MESSAGES, {}, attempts.append)
    assert text == '{"labels": []}'
    assert attempts[0]['status'] == 'ok' and attempts[0]['model_interface'] == 'claude_cli_subscription'
    assert attempts[0]['response']['model'] == 'claude-haiku-5-5'
