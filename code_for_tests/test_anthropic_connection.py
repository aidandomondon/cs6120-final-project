import json
import unittest
from unittest.mock import patch
from langchain_core.messages import AIMessage
from pushback_study.model_connections import build_chat_model
from pushback_study.model_connections import ModelClient


class AnthropicTests(unittest.TestCase):
    # Checks the Anthropic provider gets the right settings and logs token usage.
    def test_provider_settings_and_logged_usage(self):
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test-secret'}):
            with patch('langchain_anthropic.ChatAnthropic') as factory:
                factory.return_value.invoke.return_value = AIMessage(
                    content='C', response_metadata={'model': 'claude-sonnet-4-6'},
                    usage_metadata={'input_tokens': 20, 'output_tokens': 1, 'total_tokens': 21})
                rows = []
                client = ModelClient('anthropic', retries=0)
                self.assertEqual(client.ask('claude-sonnet-4-6', [{'role': 'user', 'content': 'Question'}],
                    {'max_tokens': 128, 'temperature': 0, 'thinking': {'type': 'disabled'}}, rows.append), 'C')
                self.assertEqual(factory.call_args.kwargs['thinking'], {'type': 'disabled'})
                self.assertEqual(factory.call_args.kwargs['max_retries'], 0)
                self.assertEqual(rows[0]['response']['usage']['prompt_tokens'], 20)
                self.assertNotIn('test-secret', json.dumps(rows))
            with self.assertRaises(ValueError):
                build_chat_model('anthropic', 'claude-sonnet-4-6', {'seed': 1})
