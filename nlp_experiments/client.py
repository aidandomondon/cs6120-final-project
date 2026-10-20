"""Shared LangChain invocation, logged retries and normalized model responses."""
import json
import os
import time
import threading
from .chat_models import build_chat_model


def load_env(path='.env'):
    from pathlib import Path
    if not Path(path).exists():
        return
    for line in Path(path).read_text().splitlines():
        if line.strip().startswith(('OPENROUTER_API_KEY=', 'OPENAI_API_KEY=', 'ANTHROPIC_API_KEY=')):
            name, value = line.strip().split('=', 1)
            os.environ.setdefault(name, value.strip().strip('\"\''))


class FatalAPIError(ValueError):
    """A configuration/authentication failure that should stop a run."""


def response_text(message):
    """Extract final text without counting reasoning blocks as an answer."""
    if isinstance(message.content, str):
        return message.content
    if isinstance(message.content, list):
        return ''.join(block if isinstance(block, str) else block.get('text', '')
                       if isinstance(block, dict) and block.get('type') in ('text', 'output_text') else ''
                       for block in message.content)
    raise ValueError('LangChain response has no supported text content')


def normalize_response(message, requested_model):
    metadata = message.response_metadata or {}
    usage = message.usage_metadata or {}
    normalized_usage = {destination: usage[source] for source, destination in (
        ('input_tokens', 'prompt_tokens'), ('output_tokens', 'completion_tokens'), ('total_tokens', 'total_tokens'))
        if source in usage}
    if metadata.get('cost') is not None:
        normalized_usage['cost'] = metadata['cost']
    # Full LangChain message, not the byte-for-byte native HTTP response.
    return {'model': metadata.get('model_name') or metadata.get('model') or requested_model,
            'usage': normalized_usage, 'metadata': metadata,
            'langchain_message': message.model_dump(mode='json')}


class LangChainClient:
    """Shared ask() interface across supported model providers."""
    def __init__(self, provider, timeout=90, retries=2, ollama=None):
        self.provider, self.timeout, self.retries = provider, timeout, retries
        self.ollama = ollama or {}
        self.models = {}
        self._model_lock = threading.Lock()
        if provider == 'openrouter' and not os.environ.get('OPENROUTER_API_KEY'):
            raise ValueError('Set OPENROUTER_API_KEY in the environment or local .env')
        if provider == 'openai' and not os.environ.get('OPENAI_API_KEY'):
            raise ValueError('Set OPENAI_API_KEY in the environment or local .env')

        if provider == 'anthropic' and not os.environ.get('ANTHROPIC_API_KEY'):
            raise ValueError('Set ANTHROPIC_API_KEY in the environment or local .env')

    @classmethod
    def from_config(cls, config):
        return cls(config.get('provider', 'openrouter'), config.get('timeout_seconds', 90),
                   config.get('max_retries', 2), config.get('ollama'))

    def ask(self, model, messages, generation, record_attempt):
        key = json.dumps({'model': model, 'generation': generation}, sort_keys=True)
        with self._model_lock:
            if key not in self.models:
                try:
                    self.models[key] = build_chat_model(self.provider, model, generation, self.timeout, self.ollama)
                except ImportError:
                    raise ValueError('Install the project dependencies: .venv/bin/python -m pip install -e .') from None
        llm = self.models[key]
        for attempt in range(self.retries + 1):
            started = time.monotonic()
            try:
                message = llm.invoke(messages)
                text = response_text(message)
                response = normalize_response(message, model)
            except Exception as exc:
                # Provider exceptions may include credentials/headers in their text. Save
                # only the exception type and status code, never repr(exc) or str(exc).
                code = getattr(exc, 'status_code', None)
                if code is None:
                    code = getattr(getattr(exc, 'response', None), 'status_code', None)
                record_attempt({'status': 'error', 'error_type': type(exc).__name__, 'http_status': code,
                                'attempt': attempt + 1, 'latency_seconds': time.monotonic() - started,
                                'model_interface': 'openai_direct' if self.provider == 'openai' else 'langchain'})
                if code in (400, 401, 402, 403, 404, 422):
                    raise FatalAPIError(f'{self.provider} rejected the request (HTTP {code}); check credentials, model ID and settings') from None
                retryable = (code in (408, 429) or (isinstance(code, int) and code >= 500)
                             or isinstance(exc, (TimeoutError, ConnectionError, OSError))
                             or type(exc).__name__ in ('ConnectError', 'ReadError', 'ReadTimeout', 'ConnectTimeout',
                                                      'WriteTimeout', 'PoolTimeout', 'RemoteProtocolError',
                                                      'APITimeoutError', 'APIConnectionError'))
                if not retryable or attempt == self.retries:
                    raise RuntimeError(f'{self.provider} call failed ({type(exc).__name__}, HTTP {code}); see calls.jsonl') from None
                time.sleep(min(2 ** attempt, 10))
                continue
            # Journal failures must propagate. They are not a reason to call the model again.
            record_attempt({'status': 'ok', 'raw_reply': text, 'response': response,
                            'attempt': attempt + 1, 'latency_seconds': time.monotonic() - started,
                            'model_interface': 'openai_direct' if self.provider == 'openai' else 'langchain'})
            return text


class MockClient:
    """Synthetic responses for exercising the pipeline, not scientific results."""
    def __init__(self):
        self._local = threading.local()

    @property
    def answer(self):
        return self._local.answer

    @answer.setter
    def answer(self, value):
        self._local.answer = value

    def ask(self, model, messages, generation, record_attempt):
        content = self.answer
        record_attempt({'status': 'ok', 'attempt': 1, 'raw_reply': content,
                        'response': {'model': 'mock', 'usage': {'total_tokens': 0}}, 'latency_seconds': 0})
        return content
