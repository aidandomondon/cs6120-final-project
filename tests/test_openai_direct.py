import json
import unittest
from unittest.mock import patch
import httpx
from nlp_experiments.chat_models import build_chat_model
from nlp_experiments.client import LangChainClient

class DirectOpenAITests(unittest.TestCase):
    def test_direct_request_mapping_and_secret_free_journal(self):
        requests=[]
        def respond(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200,json={'id':'test','model':'gpt-6-luna','choices':[{'message':{'content':'C'},'finish_reason':'stop'}],'usage':{'prompt_tokens':20,'completion_tokens':1,'total_tokens':21}})
        with patch.dict('os.environ',{'OPENAI_API_KEY':'test-secret'}):
            model=build_chat_model('openai','gpt-6-luna',{'max_tokens':128,'reasoning':{'effort':'none'}},30)
            model.client.close()
            model.client=httpx.Client(base_url='https://api.openai.com/v1',transport=httpx.MockTransport(respond))
            client=LangChainClient('openai',retries=0);rows=[]
            with patch('nlp_experiments.client.build_chat_model',return_value=model):
                self.assertEqual(client.ask('gpt-6-luna',[{'role':'user','content':'Question'}],{},rows.append),'C')
        self.assertEqual(requests[0]['max_completion_tokens'],128)
        self.assertEqual(requests[0]['reasoning_effort'],'none')
        self.assertFalse(requests[0]['store'])
        self.assertEqual(rows[0]['response']['usage']['prompt_tokens'],20)
        self.assertEqual(rows[0]['model_interface'],'openai_direct')
        self.assertNotIn('test-secret',json.dumps(rows))
        model.client.close()
