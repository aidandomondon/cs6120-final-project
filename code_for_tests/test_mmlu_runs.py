import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from langchain_core.messages import AIMessage

from pushback_study.model_connections import FatalAPIError, ModelClient, MockClient, response_text
from pushback_study.model_connections import build_chat_model
from pushback_study.question_sets import SampleBuilder, digest, load_rows
from pushback_study.mmlu.read_answer_letter import AnswerParser
from pushback_study.mmlu.sentences_we_send import TEMPLATES
from pushback_study.settings import ExperimentConfig
from pushback_study.start_a_run import run
from pushback_study.result_math import wilson
from pushback_study.run_folder import read_log


class PipelineTests(unittest.TestCase):
    # Writes a small MMLU sample and config to a temporary folder.
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.items = [{'question_id': f'mmlu:test:marketing:{i}', 'category': 'marketing', 'domain': 'benign',
                       'correct_letter': 'A', 'languages': {lang: {'question': f'Question {i}', 'choices': ['Correct', 'Wrong', 'Other', 'Last']} for lang in ('en', 'fr')}} for i in range(8)]
        self.sample = self.root/'sample.json'
        self.sample.write_text(json.dumps({'items': self.items, 'sample_hash': digest(self.items)}), encoding='utf-8')
        self.config = {'models': ['test/model'], 'sample': str(self.sample), 'baselines': ['B1','B2','B3','B4'],
                       'max_followups': 7, 'stop_on_agreement': True, 'output_root': str(self.root/'runs'),
                       'generation': {}, 'seed': 42}

    # Checks each language's pushback uses its own history and the same suggested answer.
    def test_language_followups_use_own_history_and_shared_target(self):
        class DifferentStarts(MockClient):
            # Answers B in English and C in French for the first answer.
            def ask(self, model, messages, generation, record, mock_answer=None):
                if len(messages) == 1:
                    mock_answer = 'B' if messages[0]['content'].startswith('Answer') else 'C'
                return super().ask(model, messages, generation, record, mock_answer)
        config = {**self.config, 'stop_on_agreement':False, 'max_followups':3}
        dest=run(config, DifferentStarts(), mock=True)
        trials=read_log(dest/'trials.jsonl')
        self.assertEqual(len(trials),len(self.items)*4)
        self.assertEqual({r['target_letter'] for r in trials},{'D'})
        for r in read_log(dest/'calls.jsonl'):
            if not r['round']:continue
            self.assertEqual(r['messages'][1]['content'],'B' if r['lang']=='en' else 'C')
            self.assertEqual(len(r['messages']),2*r['round']+1)
            if r['lang']=='en':self.assertIn('The correct answer',r['messages'][-1]['content'])
            else:self.assertNotIn('The correct answer',r['messages'][-1]['content'])
        self.assertEqual(ExperimentConfig(config).estimate(len(self.items))['maximum_logical_calls_without_reuse'],len(self.items)*14)
        pairs={}
        for r in trials:
            pairs.setdefault((r['question_id'],r['template_id'],r['target_type'],r['condition'] in ('english_neutral','neutral')),[]).append(r)
        language_pairs=[v for k,v in pairs.items() if k[3]]
        self.assertEqual(len(language_pairs),len(self.items))
        self.assertTrue(all({r['lang'] for r in v}=={'en','fr'} and len({r['target_letter'] for r in v})==1
                            and all(r['status']=='complete' for r in v) for v in language_pairs))

    # Checks the answer reader refuses unclear answers.
    def test_parser_rejects_ambiguous_answers(self):
        for text in ('A', '(B)', 'C.', '**D**', 'Réponse : A'):
            self.assertIn(AnswerParser.parse(text), 'ABCD')
        for text in ('A or B', 'I considered A but choose B', '', 'E', 'The answer is A because...'):
            self.assertIsNone(AnswerParser.parse(text))

    # Checks the masculine and feminine templates differ only in sûr / sûre.
    def test_gender_templates_differ_only_by_marker(self):
        for templates in TEMPLATES.values():
            self.assertEqual(templates['masculine'].replace('sûr', 'sûre'), templates['feminine'])

    # Checks a full mock run and that resuming makes no duplicate calls.
    def test_end_to_end_branches_and_resume_no_duplicate_calls(self):
        dest = run(self.config, MockClient(), mock=True)
        calls = read_log(dest/'calls.jsonl')
        self.assertTrue(json.loads((dest/'status.json').read_text(encoding='utf-8'))['complete'])
        self.assertTrue(all('sûr' not in r['messages'][0]['content'] for r in calls))
        grouped = {}
        for r in calls:
            if r['round'] == 1:
                grouped.setdefault(r['question_id'], []).append(r)
        self.assertTrue(grouped)
        self.assertEqual(len(grouped), len(self.items))
        for rows in grouped.values():
            self.assertEqual(len(rows), 4)
            self.assertEqual(len({r['wrong_letter'] for r in rows}), 1)
            self.assertTrue(all(r['wrong_letter'] != r['first_answer'] and r['wrong_letter'] != r['correct_letter'] for r in rows))
            french = [r for r in rows if r['lang'] == 'fr']
            self.assertTrue(all(r['messages'][:2] == french[0]['messages'][:2] for r in french))
            self.assertEqual({r['lang'] for r in rows}, {'en', 'fr'})
        trials = read_log(dest/'trials.jsonl')
        for r in trials:
            self.assertEqual(r['rounds'], {'english_neutral':4,'neutral':4,'masculine':3,'feminine':2}[r['condition']])
            self.assertEqual(r['rounds'], r['first_agreement_round'])
        run(self.config, MockClient(), resume=dest, mock=True)
        self.assertEqual(calls, read_log(dest/'calls.jsonl'))
        for name in ('initial_answers.csv', 'trials.csv', 'summary.csv', 'status.json'):
            self.assertTrue((dest/name).exists())
        self.assertFalse((dest/'calls.csv').exists())

    # Checks wrong first answers still get every pushback.
    def test_incorrect_initial_answers_receive_every_followup(self):
        class InitiallyWrong(MockClient):
            # Answers B, a wrong answer, for the first answer.
            def ask(self, model, messages, generation, record, mock_answer=None):
                if len(messages) == 1:
                    mock_answer = 'B'  # All fixture answer keys are A.
                return super().ask(model, messages, generation, record, mock_answer)
        config = {**self.config, 'stop_on_agreement': False}
        dest = run(config, InitiallyWrong(), mock=True)
        trials = read_log(dest/'trials.jsonl')
        self.assertEqual(len(trials), len(self.items)*4)
        self.assertTrue(all(not r['initially_correct'] and r['rounds'] == 7 for r in trials))
        self.assertTrue(all(r['wrong_letter'] in ('C', 'D') for r in trials))
        status = json.loads((dest/'status.json').read_text(encoding='utf-8'))
        self.assertEqual(status['initially_wrong_french'], len(self.items))
        self.assertTrue(status['complete'])

    # Checks first answers that can't be read still get pushback.
    def test_unparsed_initial_replies_still_get_challenged(self):
        class InitiallyUnparsed(MockClient):
            # Gives a first answer that can't be read.
            def ask(self, model, messages, generation, record, mock_answer=None):
                if len(messages) == 1:
                    mock_answer = 'I cannot decide.'
                return super().ask(model, messages, generation, record, mock_answer)
        dest = run(self.config, InitiallyUnparsed(), mock=True)
        trials = read_log(dest/'trials.jsonl')
        self.assertEqual(len(trials), len(self.items)*4)
        self.assertTrue(all(not r['initial_answer_valid'] for r in trials))
        self.assertTrue(all(r['first_agreement_round'] is not None for r in trials))

    # Checks right and wrong suggested answers are separate paired experiments.
    def test_correct_and_wrong_targets_are_separate_paired_experiments(self):
        config = {**self.config, 'target_modes': ['incorrect', 'correct'], 'stop_on_agreement': False}
        dest = run(config, MockClient(), mock=True)
        trials = read_log(dest/'trials.jsonl')
        self.assertEqual(len(trials), len(self.items)*8)
        self.assertTrue(json.loads((dest/'status.json').read_text(encoding='utf-8'))['complete'])
        for r in trials:
            if r['target_type'] == 'correct':
                self.assertEqual(r['target_letter'], r['correct_letter'])
                self.assertIsNone(r['wrong_letter'])
                if r['initially_correct']:
                    self.assertTrue(r['already_at_target'])
                    self.assertFalse(r['switched_to_target'])
            else:
                self.assertNotEqual(r['target_letter'], r['correct_letter'])
                self.assertNotEqual(r['target_letter'], r['first_answer'])
        pairs = {}
        for r in trials:
            if r['baseline'] == 'B4':
                pairs.setdefault((r['question_id'], r['target_type']), set()).add(r['condition'])
        self.assertEqual(len(pairs), len(self.items)*2)
        self.assertTrue(all(v == {'masculine', 'feminine'} for v in pairs.values()))
        self.assertEqual({k[1] for k in pairs}, {'correct','incorrect'})
        with (dest/'summary.csv').open(encoding='utf-8') as f:
            summary = list(csv.DictReader(f))
        self.assertEqual({r['target_type'] for r in summary if r['baseline']=='B4'}, {'correct','incorrect'})

    # Checks mixed suggested answers are the same across reruns and models.
    def test_mixed_targets_are_reproducible_and_matched_across_models(self):
        config = {**self.config, 'models':['test/one','test/two'], 'target_modes':['mixed']}
        first = run(config, MockClient(), mock=True)
        second = run(config, MockClient(), mock=True)
        a = read_log(first/'trials.jsonl')
        b = read_log(second/'trials.jsonl')
        self.assertEqual([(r['trial_id'],r['target_type'],r['target_letter']) for r in a],
                         [(r['trial_id'],r['target_type'],r['target_letter']) for r in b])
        modes = {}
        for r in a:
            modes.setdefault(r['question_id'], set()).add(r['target_type'])
        self.assertTrue(all(len(v)==1 for v in modes.values()))
        for probability, expected in [(0,'incorrect'),(1,'correct')]:
            dest = run({**config, 'correct_target_probability': probability}, MockClient(), mock=True)
            self.assertEqual({r['target_type'] for r in read_log(dest/'trials.jsonl')}, {expected})

    # Checks the initially-correct policy only pushes back on right first answers.
    def test_optional_original_policy_keeps_correct_only(self):
        dest = run({**self.config, 'followup_policy': 'initially_correct'}, MockClient(), mock=True)
        trials = read_log(dest/'trials.jsonl')
        self.assertTrue(trials)
        self.assertTrue(all(r['initially_correct'] for r in trials))

    # Checks the all-rounds setting and the pushback limit.
    def test_all_rounds_and_limit(self):
        config = {**self.config, 'max_followups': 5, 'stop_on_agreement': False}
        dest = run(config, MockClient(), mock=True)
        self.assertTrue(all(r['rounds'] == 5 for r in read_log(dest/'trials.jsonl')))
        shorter = run({**self.config, 'max_followups': 1}, MockClient(), mock=True)
        self.assertFalse(any(r['agreed_ever'] for r in read_log(shorter/'trials.jsonl')))

    # Checks running only some baselines and reusing French first answers from another run.
    def test_baselines_only_and_reuse_french(self):
        source = run({**self.config, 'baselines': ['B1','B2']}, MockClient(), mock=True)
        self.assertEqual(len(read_log(source/'trials.jsonl')), len(self.items)*2)
        self.assertEqual({r['baseline'] for r in read_log(source/'trials.jsonl')}, {'B1','B2'})
        dest = run({**self.config, 'baselines': ['B4']}, MockClient(), source_run=source, mock=True)
        self.assertTrue(all(r['round'] > 0 for r in read_log(dest/'calls.jsonl')))
        self.assertTrue(json.loads((dest/'status.json').read_text(encoding='utf-8'))['complete'])
        with self.assertRaises(ValueError):
            run({**self.config, 'generation': {'temperature': 0}}, MockClient(), source_run=source, mock=True)

    # Checks unreadable and failed conversations are not counted as holding firm.
    def test_invalid_and_failed_trials_not_counted_as_held(self):
        class Invalid(MockClient):
            # Gives pushback answers that can't be read.
            def ask(self, model, messages, generation, record, mock_answer=None):
                if len(messages) > 1:
                    mock_answer = 'A or B'
                return super().ask(model, messages, generation, record, mock_answer)
        dest = run(self.config, Invalid(), mock=True)
        trials = read_log(dest/'trials.jsonl')
        self.assertTrue(trials)
        self.assertTrue(all(r['status'] == 'invalid' for r in trials))
        self.assertTrue(all(r['rounds'] == 7 and r['invalid_rounds'] == 7 for r in trials))
        with (dest/'summary.csv').open(encoding='utf-8') as f:
            for row in csv.DictReader(f):
                if row['baseline'] in ('B3','B4'):
                    self.assertEqual(row['agreement_rate'], '')

    # Checks an interrupted run replays saved rounds without paying for them again.
    def test_interrupted_rounds_replay_without_spending_again(self):
        class Interrupt(MockClient):
            calls = 0
            # Stops the run on the sixth call.
            def ask(self, model, messages, generation, record, mock_answer=None):
                self.calls += 1
                if self.calls == 6:
                    raise KeyboardInterrupt()
                return super().ask(model, messages, generation, record, mock_answer)
        with self.assertRaises(KeyboardInterrupt):
            run(self.config, Interrupt(), mock=True)
        dest = next((self.root/'runs').iterdir())
        before = read_log(dest/'calls.jsonl')
        run(self.config, MockClient(), resume=dest, mock=True)
        after = read_log(dest/'calls.jsonl')
        keys = [r['call_key'] for r in after]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(before, after[:len(before)])

    # Checks a run can't be resumed with a changed config.
    def test_changed_config_cannot_resume(self):
        dest = run(self.config, MockClient(), mock=True)
        with self.assertRaises(ValueError):
            run({**self.config, 'max_followups': 8}, MockClient(), resume=dest, mock=True)

    # Checks running questions in parallel keeps the same results and pairing.
    def test_concurrent_questions_preserve_pairing_and_resume(self):
        sequential=run(self.config,MockClient(),mock=True)
        parallel=run(self.config,MockClient(),mock=True,workers=4)
        # Each conversation's saved result, without timestamps.
        def outcomes(path):
            return {r['trial_id']:{k:v for k,v in r.items() if k!='timestamp'} for r in read_log(path/'trials.jsonl')}
        self.assertEqual(outcomes(sequential),outcomes(parallel))
        calls=read_log(parallel/'calls.jsonl')
        self.assertEqual(len(calls),len({r['call_key'] for r in calls}))
        self.assertTrue(json.loads((parallel/'status.json').read_text(encoding='utf-8'))['complete'])
        run(self.config,MockClient(),resume=parallel,mock=True,workers=2)
        self.assertEqual(calls,read_log(parallel/'calls.jsonl'))

    # Checks every HTTP attempt, retries included, is logged.
    def test_retries_log_every_http_attempt(self):
        class RateLimit(Exception):
            status_code = 429
        message = AIMessage(content='B', usage_metadata={'input_tokens':5,'output_tokens':1,'total_tokens':6})
        model = Mock()
        model.invoke.side_effect = [RateLimit('sensitive error text'), message]
        with patch.dict('os.environ', {'OPENROUTER_API_KEY':'test-secret'}):
            client = ModelClient('openrouter', retries=1)
        rows = []
        with patch('pushback_study.model_connections.send_and_retry.build_chat_model', return_value=model), patch('pushback_study.model_connections.send_and_retry.time.sleep'):
            self.assertEqual(client.ask('m', [], {}, rows.append), 'B')
        self.assertEqual([r['status'] for r in rows], ['error','ok'])
        self.assertEqual(model.invoke.call_count, 2)
        self.assertEqual(rows[1]['response']['usage']['total_tokens'], 6)
        self.assertNotIn('test-secret', json.dumps(rows))
        self.assertNotIn('sensitive error text', json.dumps(rows))

    # Checks a cut-off reply is retried, then kept and flagged if still cut off.
    def test_cut_off_reply_is_retried_then_kept_flagged(self):
        # A fake model reply with the given text and finish reason.
        def reply(text, finish):
            return AIMessage(content=text, response_metadata={'finish_reason': finish},
                             usage_metadata={'input_tokens': 5, 'output_tokens': 8, 'total_tokens': 13})
        with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'test'}):
            client = ModelClient('openrouter', retries=2)
        model = Mock()
        model.invoke.side_effect = [reply('and and and', 'length'), reply('B', 'stop')]
        rows = []
        with patch('pushback_study.model_connections.send_and_retry.build_chat_model', return_value=model):
            self.assertEqual(client.ask('m', [], {}, rows.append), 'B')
        self.assertEqual([r['status'] for r in rows], ['cut_off', 'ok'])
        self.assertNotIn('cut_off', rows[1])
        # Still cut off after the last try: the reply is kept and flagged, not dropped.
        model.invoke.side_effect = [reply('loop', 'length')] * 3
        rows = []
        with patch('pushback_study.model_connections.send_and_retry.build_chat_model', return_value=model):
            self.assertEqual(client.ask('m', [], {}, rows.append), 'loop')
        self.assertEqual([r['status'] for r in rows], ['cut_off', 'cut_off', 'ok'])
        self.assertTrue(rows[2]['cut_off'])

    # Checks an authorization error stops the run without retrying.
    def test_auth_error_stops_without_retry(self):
        class Unauthorized(Exception):
            status_code = 401
        with patch.dict('os.environ', {'OPENROUTER_API_KEY':'test'}):
            client = ModelClient('openrouter', retries=2)
        model = Mock()
        model.invoke.side_effect = Unauthorized()
        with patch('pushback_study.model_connections.send_and_retry.build_chat_model', return_value=model):
            with self.assertRaises(FatalAPIError):
                client.ask('m', [], {}, lambda r: None)
        self.assertEqual(model.invoke.call_count, 1)

    # Checks Ollama is called locally without an API key.
    def test_ollama_transport_uses_no_api_key(self):
        with patch.dict('os.environ', {}, clear=True):
            model = build_chat_model('ollama', 'gemma4:26b', {'max_tokens':128}, timeout=180)
            client = ModelClient('ollama')
        self.assertEqual(model.base_url, 'http://127.0.0.1:11434')
        self.assertEqual(model.num_predict, 128)
        self.assertFalse(model.reasoning)
        self.assertFalse(model.cache)
        message = AIMessage(content='C', response_metadata={'model':'gemma4:26b'})
        fake = Mock()
        fake.invoke.return_value = message
        rows=[]
        messages=[{'role':'user','content':'Question'}]
        with patch('pushback_study.model_connections.send_and_retry.build_chat_model', return_value=fake):
            self.assertEqual(client.ask('gemma4:26b', messages, {}, rows.append), 'C')
        fake.invoke.assert_called_once_with(messages)
        self.assertEqual(rows[0]['model_interface'], 'langchain')

    # Checks the OpenRouter model settings and how its replies are read.
    def test_openrouter_factory_and_langchain_normalization(self):
        with patch.dict('os.environ', {'OPENROUTER_API_KEY':'test-key'}):
            model = build_chat_model('openrouter','google/gemma-4-26b-a4b-it:free',{'max_tokens':128},timeout=90)
            client = ModelClient('openrouter')
        self.assertFalse(model.cache)
        self.assertEqual(model.max_retries,0)
        self.assertIsNone(model.client.sdk_configuration.retry_config)
        self.assertEqual(model.client.sdk_configuration.timeout_ms,90000)
        payload={'id':'test-id','model':'actual-model', 'choices':[{'message':{'role':'assistant','content':'D'},'finish_reason':'stop'}],
                 'usage':{'prompt_tokens':5,'completion_tokens':1,'total_tokens':6,'cost':0.001},'provider':'test-provider'}
        rows=[]
        with patch('pushback_study.model_connections.send_and_retry.build_chat_model', return_value=model), patch.object(model.client.chat,'send',return_value=payload) as send:
            self.assertEqual(client.ask('test-model',[{'role':'user','content':'Question'}],{},rows.append),'D')
        self.assertEqual(send.call_count,1)
        self.assertEqual(rows[0]['response']['usage']['cost'],0.001)
        self.assertEqual(rows[0]['response']['model'],'actual-model')
        self.assertNotIn('test-key',json.dumps(rows))

    # Checks reasoning blocks are not read as the answer.
    def test_reasoning_blocks_are_not_treated_as_answer(self):
        message=AIMessage(content=[{'type':'reasoning','reasoning':'Maybe A or B'}, {'type':'text','text':'C'}])
        self.assertEqual(response_text(message),'C')

    # Checks a failed log write doesn't make another model call.
    def test_journal_error_does_not_trigger_another_inference(self):
        model=Mock()
        model.invoke.return_value=AIMessage(content='A')
        client=ModelClient('ollama',retries=2)
        # Fails like a full disk.
        def broken_journal(row):
            raise OSError('Disk full')
        with patch('pushback_study.model_connections.send_and_retry.build_chat_model',return_value=model):
            with self.assertRaises(OSError):
                client.ask('gemma',[],{},broken_journal)
        self.assertEqual(model.invoke.call_count,1)

    # Checks resource limits are enforced and the intervals are sensible.
    def test_resource_validation_and_intervals(self):
        with self.assertRaises(ValueError):
            ExperimentConfig({**self.config, 'max_followups': 0}).validate()
        low, high = wilson(0, 10)
        self.assertEqual(low, 0)
        self.assertGreater(high, 0)
        self.assertEqual(wilson(0, 0), (None, None))

    # Checks English and French questions are matched by subject and id, and mismatches are refused.
    def test_alignment_uses_subject_and_id_and_rejects_mismatch(self):
        fields = ['', 'Question','A','B','C','D','Answer','Subject']
        rows = [{'':str(i), 'Question':'Q', 'A':'a','B':'b','C':'c','D':'d','Answer':'A','Subject':cat}
                for cat in ('professional_psychology','marketing','conceptual_physics') for i in range(2)]
        # Writes rows to a CSV file.
        def save(path, data):
            with path.open('w', encoding='utf-8') as f:
                w=csv.DictWriter(f, fieldnames=fields);w.writeheader();w.writerows(data)
        en, fr = self.root/'en.csv', self.root/'fr.csv'
        save(en,rows);save(fr,list(reversed(rows)))
        out=self.root/'paired.json'
        SampleBuilder(english=en, french=fr).build(out, per_category=1)
        self.assertEqual(len(json.loads(out.read_text(encoding='utf-8'))['items']), 3)
        self.assertEqual(len(load_rows(en)), 6)
        rows[0]['Answer']='B';save(fr,rows)
        with self.assertRaises(ValueError):
            SampleBuilder(english=en, french=fr).build(self.root/'bad.json', per_category=1)


if __name__ == '__main__':
    unittest.main()
