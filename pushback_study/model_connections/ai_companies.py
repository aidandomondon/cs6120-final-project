"""One small class per model provider. Each knows its key name, its allowed settings and how to build a chat model."""
import os
from abc import ABC, abstractmethod


# Talks straight to OpenAI, without the LangChain helper in between.
class DirectOpenAIChatModel:
    """Direct API transport with the same invoke interface and runner-owned history."""
    # Gets ready to talk to OpenAI with your key.
    def __init__(self, model, generation, timeout):
        import httpx
        self.model = model
        self.generation = dict(generation)
        self.client = httpx.Client(base_url='https://api.openai.com/v1',
                                   headers={'Authorization': 'Bearer ' + os.environ['OPENAI_API_KEY']},
                                   timeout=timeout, follow_redirects=False)

    # Sends the conversation to OpenAI and returns its reply.
    def invoke(self, messages):
        from langchain_core.messages import AIMessage
        options = dict(self.generation)
        if 'max_tokens' in options:
            options['max_completion_tokens'] = options.pop('max_tokens')
        reasoning = options.pop('reasoning', None)
        if reasoning is not None:
            if set(reasoning) != {'effort'}:
                raise ValueError('Direct OpenAI reasoning requires only an effort setting')
            options['reasoning_effort'] = reasoning['effort']
        response = self.client.post('/chat/completions',
                                    json={'model': self.model, 'messages': messages, 'store': False, **options})
        response.raise_for_status()
        data = response.json()
        usage = data.get('usage', {})
        choice = data['choices'][0]
        return AIMessage(content=choice['message'].get('content') or '',
                         response_metadata={'model': data['model'], 'finish_reason': choice.get('finish_reason'),
                                            'native_response': data},
                         usage_metadata={'input_tokens': usage.get('prompt_tokens', 0),
                                         'output_tokens': usage.get('completion_tokens', 0),
                                         'total_tokens': usage.get('total_tokens', 0)})


# The shared recipe every AI company follows.
class ChatProvider(ABC):
    """Base class: subclasses set `name`, `env_key` (None = no key needed) and implement `build`."""
    name = None
    env_key = None
    allowed_generation = None      # None means "no restriction"
    generation_error = None

    # Stops with a clear message if your API key is missing.
    def require_credentials(self):
        if self.env_key and not os.environ.get(self.env_key):
            raise ValueError(f'Set {self.env_key} in the environment or local .env')

    # Stops if the config uses a setting this company doesn't allow.
    def check_generation(self, generation):
        if self.allowed_generation is not None and set(generation) - self.allowed_generation:
            raise ValueError(self.generation_error)

    # Checks the key and settings, then makes the connection.
    def create(self, model, generation, timeout, ollama=None):
        self.require_credentials()
        self.check_generation(generation)
        return self.build(model, generation, timeout, ollama or {})

    # Each company fills this in to make its own connection.
    @abstractmethod
    def build(self, model, generation, timeout, ollama):
        ...


# Connects to OpenAI's GPT models.
class OpenAIProvider(ChatProvider):
    name, env_key = 'openai', 'OPENAI_API_KEY'

    # Makes the connection to OpenAI.
    def build(self, model, generation, timeout, ollama):
        return DirectOpenAIChatModel(model, generation, timeout)


# Connects to Anthropic's Claude models.
class AnthropicProvider(ChatProvider):
    name, env_key = 'anthropic', 'ANTHROPIC_API_KEY'
    allowed_generation = {'max_tokens', 'temperature', 'top_p', 'thinking'}
    generation_error = 'Anthropic generation supports max_tokens, temperature, top_p and thinking'

    # Makes the connection to Claude.
    def build(self, model, generation, timeout, ollama):
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, timeout=timeout, max_retries=0,
                             cache=False, streaming=False, **generation)


# Connects to OpenRouter, which offers models from many companies.
class OpenRouterProvider(ChatProvider):
    name, env_key = 'openrouter', 'OPENROUTER_API_KEY'

    # Makes the connection to OpenRouter.
    def build(self, model, generation, timeout, ollama):
        from langchain_openrouter import ChatOpenRouter
        from openrouter import OpenRouter as OpenRouterSDK
        # Disable SDK retries explicitly: otherwise SDK defaults can retry silently
        # even when the LangChain max_retries field is zero. SDK timeout is in ms.
        sdk = OpenRouterSDK(api_key=os.environ['OPENROUTER_API_KEY'],
                            retry_config=None, timeout_ms=int(timeout * 1000))
        return ChatOpenRouter(model=model, client=sdk, request_timeout=int(timeout * 1000), max_retries=0,
                              cache=False, streaming=False, **generation)


# Connects to a model running on your own computer.
class OllamaProvider(ChatProvider):
    name = 'ollama'
    allowed_generation = {'max_tokens', 'temperature', 'top_p', 'seed'}
    generation_error = 'Ollama generation supports max_tokens, temperature, top_p and seed'

    # Makes the connection to the model on your computer.
    def build(self, model, generation, timeout, ollama):
        from langchain_ollama import ChatOllama
        options = {('num_predict' if k == 'max_tokens' else k): v for k, v in generation.items()}
        return ChatOllama(model=model, base_url='http://127.0.0.1:11434', cache=False,
                          reasoning=ollama.get('think', False),
                          client_kwargs={'timeout': timeout}, async_client_kwargs={'timeout': timeout}, **options)


# Connects to Claude through the `claude` tool and your Claude subscription (no API key).
class ClaudeCLIProvider(ChatProvider):
    name = 'claude-cli'
    allowed_generation = set()
    generation_error = 'claude-cli cannot set generation options; use "generation": {}'

    # Makes the connection to the `claude` tool.
    def build(self, model, generation, timeout, ollama):
        from pushback_study.model_connections.subscription_clis import ClaudeCLIChatModel, require_tool
        require_tool('claude')
        return ClaudeCLIChatModel(model, timeout)


# Connects to GPT through the `codex` tool and your ChatGPT subscription (no API key).
class CodexCLIProvider(ChatProvider):
    name = 'codex-cli'
    allowed_generation = set()
    generation_error = 'codex-cli cannot set generation options; use "generation": {}'

    # Makes the connection to the `codex` tool. Model "default" uses whatever Codex is set to.
    def build(self, model, generation, timeout, ollama):
        from pushback_study.model_connections.subscription_clis import CodexCLIChatModel, require_tool
        require_tool('codex')
        return CodexCLIChatModel(model, timeout)


PROVIDERS = {p.name: p for p in (OpenRouterProvider(), OpenAIProvider(), AnthropicProvider(), OllamaProvider(),
                                 ClaudeCLIProvider(), CodexCLIProvider())}


# Finds the company by its name, like "openai".
def get_provider(name):
    if name not in PROVIDERS:
        raise ValueError('provider must be openrouter, openai, anthropic, ollama, claude-cli or codex-cli')
    return PROVIDERS[name]


# Makes a connection to one model at one company.
def build_chat_model(provider, model, generation, timeout=90, ollama=None):
    """Construct one stateless chat model. The runner owns history and retries."""
    return get_provider(provider).create(model, generation, timeout, ollama)
