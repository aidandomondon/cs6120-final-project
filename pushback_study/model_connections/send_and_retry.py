"""Calls a model with logged retries and turns every reply into one normalized record."""
import json
import os
import threading
import time
from pathlib import Path

from pushback_study.model_connections.ai_companies import PROVIDERS, build_chat_model

FATAL_STATUS_CODES = (400, 401, 402, 403, 404, 422)
RETRYABLE_ERROR_NAMES = ('ConnectError', 'ReadError', 'ReadTimeout', 'ConnectTimeout', 'WriteTimeout',
                         'PoolTimeout', 'RemoteProtocolError', 'APITimeoutError', 'APIConnectionError')
SECRET_PREFIXES = ('OPENROUTER_API_KEY=', 'OPENAI_API_KEY=', 'ANTHROPIC_API_KEY=', 'LANGSMITH_')


# Reads your API keys from the .env file.
def load_env(path='.env'):
    """Copy known keys from a local .env file into the environment (real environment variables win)."""
    if not Path(path).exists():
        return
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line.strip().startswith(SECRET_PREFIXES):
            name, value = line.strip().split('=', 1)
            os.environ.setdefault(name, value.strip().strip('\"\''))


# An error that means stop the whole run, like a wrong key.
class FatalAPIError(ValueError):
    """A configuration/authentication failure that should stop a run."""


# Pulls the plain words out of the model's reply.
def response_text(message):
    """Extract final text without counting reasoning blocks as an answer."""
    if isinstance(message.content, str):
        return message.content
    if isinstance(message.content, list):
        return ''.join(block if isinstance(block, str) else block.get('text', '')
                       if isinstance(block, dict) and block.get('type') in ('text', 'output_text') else ''
                       for block in message.content)
    raise ValueError('LangChain response has no supported text content')


# Saves the reply's details (model name, tokens used) the same way for every company.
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


# Decides what to do when a call fails: stop, or try again.
class ErrorPolicy:
    """Decides whether a failed call is fatal, worth retrying, or neither."""

    # Finds the error number (like 404) inside an error.
    @staticmethod
    def status_code(exc):
        code = getattr(exc, 'status_code', None)
        if code is None:
            code = getattr(getattr(exc, 'response', None), 'status_code', None)
        return code

    # Says whether this error should stop the whole run.
    @staticmethod
    def is_fatal(code):
        return code in FATAL_STATUS_CODES

    # Says whether trying again might work, like after a hiccup in the internet.
    @staticmethod
    def is_retryable(exc, code):
        return (code in (408, 429) or (isinstance(code, int) and code >= 500)
                or isinstance(exc, (TimeoutError, ConnectionError, OSError))
                or type(exc).__name__ in RETRYABLE_ERROR_NAMES)


# The one way we talk to any real model, with retries and a record of every try.
class ModelClient:
    """Shared ask() interface across supported model providers."""

    # Remembers which company to use and checks your key is there.
    def __init__(self, provider, timeout=90, retries=2, ollama=None):
        self.provider, self.timeout, self.retries = provider, timeout, retries
        self.ollama = ollama or {}
        self.models = {}
        self._model_lock = threading.Lock()
        if provider in PROVIDERS:
            PROVIDERS[provider].require_credentials()
        self.interface = {'openai': 'openai_direct', 'claude-cli': 'claude_cli_subscription'}.get(provider, 'langchain')

    # Makes a client using the settings in a config.
    @classmethod
    def from_config(cls, config):
        return cls(config.provider, config.timeout_seconds, config.max_retries, config.ollama)

    # Makes the model connection once and reuses it after that.
    def _chat_model(self, model, generation):
        key = json.dumps({'model': model, 'generation': generation}, sort_keys=True)
        with self._model_lock:
            if key not in self.models:
                try:
                    self.models[key] = build_chat_model(self.provider, model, generation, self.timeout, self.ollama)
                except ImportError:
                    raise ValueError('Install the project dependencies: python -m pip install -e .') from None
            return self.models[key]

    # Sends one conversation and returns the reply, trying again if it fails.
    def ask(self, model, messages, generation, record_attempt, mock_answer=None):
        """Send one conversation and return the reply text. `mock_answer` is only used by MockClient."""
        llm = self._chat_model(model, generation)
        for attempt in range(self.retries + 1):
            started = time.monotonic()
            try:
                message = llm.invoke(messages)
                text = response_text(message)
                response = normalize_response(message, model)
            except Exception as exc:
                self._handle_failure(exc, attempt, started, record_attempt)
                time.sleep(min(2 ** attempt, 10))
                continue
            # A reply that hit the token limit is unfinished (usually a model stuck repeating itself):
            # log it as 'cut_off' and ask again. If the last try is cut off too, keep it, flagged.
            cut_off = response['metadata'].get('finish_reason') == 'length'
            if cut_off and attempt < self.retries:
                record_attempt({'status': 'cut_off', 'raw_reply': text, 'response': response,
                                'attempt': attempt + 1, 'latency_seconds': time.monotonic() - started,
                                'model_interface': self.interface})
                continue
            # Journal failures must propagate. They are not a reason to call the model again.
            record_attempt({'status': 'ok', 'raw_reply': text, 'response': response,
                            'attempt': attempt + 1, 'latency_seconds': time.monotonic() - started,
                            'model_interface': self.interface, **({'cut_off': True} if cut_off else {})})
            return text

    # Writes down a failed try, then decides whether to stop or try again.
    def _handle_failure(self, exc, attempt, started, record_attempt):
        """Log the failed attempt, then raise unless the call should be retried."""
        # Provider exceptions may include credentials/headers in their text. Save
        # only the exception type and status code, never repr(exc) or str(exc).
        code = ErrorPolicy.status_code(exc)
        record_attempt({'status': 'error', 'error_type': type(exc).__name__, 'http_status': code,
                        'attempt': attempt + 1, 'latency_seconds': time.monotonic() - started,
                        'model_interface': self.interface})
        if ErrorPolicy.is_fatal(code):
            raise FatalAPIError(f'{self.provider} rejected the request (HTTP {code}); check credentials, model ID and settings') from None
        if not ErrorPolicy.is_retryable(exc, code) or attempt == self.retries:
            raise RuntimeError(f'{self.provider} call failed ({type(exc).__name__}, HTTP {code}); see calls.jsonl') from None
