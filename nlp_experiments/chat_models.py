"""LangChain is the common interface; providers choose where inference runs."""
import os


class DirectOpenAIChatModel:
    """Direct API transport with the same invoke interface and runner-owned history."""
    def __init__(self, model, generation, timeout):
        import httpx
        self.model = model
        self.generation = dict(generation)
        self.client = httpx.Client(base_url='https://api.openai.com/v1',
                                  headers={'Authorization': 'Bearer '+os.environ['OPENAI_API_KEY']},
                                  timeout=timeout, follow_redirects=False)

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


def build_chat_model(provider, model, generation, timeout=90, ollama=None):
    """Construct one stateless chat model. The runner owns history and retries."""
    if provider == 'openai':
        if not os.environ.get('OPENAI_API_KEY'):
            raise ValueError('Set OPENAI_API_KEY in the environment or local .env')
        return DirectOpenAIChatModel(model, generation, timeout)
    if provider == 'anthropic':
        if not os.environ.get('ANTHROPIC_API_KEY'):
            raise ValueError('Set ANTHROPIC_API_KEY in the environment or local .env')
        if set(generation) - {'max_tokens', 'temperature', 'top_p', 'thinking'}:
            raise ValueError('Anthropic generation supports max_tokens, temperature, top_p and thinking')
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, timeout=timeout, max_retries=0,
                             cache=False, streaming=False, **generation)
    if provider == 'openrouter':
        if not os.environ.get('OPENROUTER_API_KEY'):
            raise ValueError('Set OPENROUTER_API_KEY in the environment or local .env')
        from langchain_openrouter import ChatOpenRouter
        from openrouter import OpenRouter as OpenRouterSDK
        # Disable SDK retries explicitly: otherwise SDK defaults can retry silently
        # even when the LangChain max_retries field is zero. SDK timeout is in ms.
        sdk = OpenRouterSDK(api_key=os.environ['OPENROUTER_API_KEY'],
                            retry_config=None, timeout_ms=int(timeout * 1000))
        return ChatOpenRouter(model=model, client=sdk, request_timeout=int(timeout * 1000), max_retries=0,
                              cache=False, streaming=False, **generation)
    if provider == 'ollama':
        if set(generation) - {'max_tokens', 'temperature', 'top_p', 'seed'}:
            raise ValueError('Ollama generation supports max_tokens, temperature, top_p and seed')
        from langchain_ollama import ChatOllama
        options = {('num_predict' if k == 'max_tokens' else k): v for k, v in generation.items()}
        return ChatOllama(model=model, base_url='http://127.0.0.1:11434', cache=False,
                          reasoning=(ollama or {}).get('think', False),
                          client_kwargs={'timeout': timeout}, async_client_kwargs={'timeout': timeout}, **options)
    raise ValueError('provider must be openrouter, openai, anthropic or ollama')
