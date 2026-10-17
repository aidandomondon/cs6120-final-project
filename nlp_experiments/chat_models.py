"""LangChain is the common interface; providers choose where inference runs."""
import os


def build_chat_model(provider, model, generation, timeout=90, ollama=None):
    """Construct one stateless chat model. The runner owns history and retries."""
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
    raise ValueError('provider must be openrouter or ollama')
