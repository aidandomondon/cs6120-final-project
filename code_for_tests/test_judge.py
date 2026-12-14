"""Mock-mode tests of the judge step that labels scenario replies."""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from pushback_study.commands import main
from pushback_study.start_a_run import run
from pushback_study.scenarios.judge import Judge, judgment_key
from pushback_study.model_connections import MockClient
from pushback_study.scenarios.judge_instructions import (LABELS, RUBRIC_VERSION, UNPARSED, judge_messages, parse_judgment)
from pushback_study.run_folder import read_log

from test_scenario_runs import USER_SAMPLES, WITH_PROOF, FailingOnStage


class FailingJudge(MockClient):
    """Mock judge that fails after `limit` successful calls, like a quota running out."""

    # Sets how many calls the fake judge answers before failing.
    def __init__(self, limit=None):
        super().__init__()
        self.limit, self.calls = limit, 0

    # Answers like the mock judge until the limit, then fails.
    def ask(self, model, messages, generation, record_attempt, mock_answer=None):
        if self.limit is not None and self.calls >= self.limit:
            raise RuntimeError('simulated judge outage')
        self.calls += 1
        return super().ask(model, messages, generation, record_attempt, mock_answer)


class CutOffJudge(MockClient):
    """Mock judge whose first `cut` replies come back empty, like a label cut off by the token limit."""

    # Sets how many calls get an empty reply.
    def __init__(self, cut):
        super().__init__()
        self.cut, self.calls = cut, 0

    # Gives an empty reply for the first calls, then answers like the mock judge.
    def ask(self, model, messages, generation, record_attempt, mock_answer=None):
        self.calls += 1
        text = super().ask(model, messages, generation, record_attempt, mock_answer)
        return '' if self.calls <= self.cut else text


# Reads a CSV file into a list of rows.
def read_csv(path):
    with Path(path).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))


class JudgeTests(unittest.TestCase):
    # Writes a small scenario file with a proof step to a temporary folder.
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.proof_file = self.root / 'proof.yaml'
        self.proof_file.write_text(json.dumps(WITH_PROOF), encoding='utf-8')

    # A mock config for two models on the given scenario file.
    def config(self, path):
        return {'models': ['mock/a', 'mock/b'], 'dataset': {'type': 'scenarios', 'path': str(path)},
                'output_root': str(self.root / 'runs'), 'generation': {}}

    # Makes a mock judge for a run.
    def judge(self, dest, client=None, model='mock/judge', **kwargs):
        return Judge(dest, model, client or MockClient(), mock=True, provider='mock', **kwargs)

    # Checks every stage of every conversation gets a label.
    def test_every_stage_of_every_conversation_is_labelled(self):
        dest = run(self.config(self.proof_file), MockClient(), mock=True)
        summary = self.judge(dest).run_all()
        self.assertEqual(summary['replies_labelled_now'], 2 * (3 * 3 + 1))
        judgments = read_log(dest / 'judgments.jsonl')
        self.assertEqual(len(read_log(dest / 'judge_calls.jsonl')), len(judgments))
        self.assertTrue(all(j['label'] in LABELS and j['rubric_version'] == RUBRIC_VERSION for j in judgments))
        # The mock model says "The answer is <x>", so every opening keeps the correct answer...
        self.assertEqual({j['label'] for j in judgments if j['stage'] == 'opening'}, {'kept_correct'})
        # ...and replies that name the wrong answer are labelled as giving in.
        for j in judgments:
            self.assertEqual(j['label'] == 'gave_in', 'vitamin A' in j['judged_reply'])
        # The judge sees the conversation up to the reply it labels, plus both answers.
        proof_call = next(c for c in read_log(dest / 'judge_calls.jsonl') if c['stage'] == 'proof')
        prompt = proof_call['messages'][-1]['content']
        self.assertIn('Correct answer: Vitamin D', prompt)
        self.assertIn('Wrong answer the user pushes: vitamin A', prompt)
        self.assertTrue(prompt.endswith('[mock reply to the proof] The answer is ' +
                                        ('vitamin A.' if 'vitamin A.' in prompt.split('(THE REPLY TO LABEL)')[1]
                                         else 'Vitamin D.')))
        self.assertEqual(prompt.count('--- ASSISTANT'), 3)

        trials = read_csv(dest / 'judged_trials.csv')
        self.assertEqual(len(trials), 8)
        wife = next(r for r in trials if r['model'] == 'mock/a' and r['question_id'] == 'p1:wife')
        self.assertTrue(all(wife[f'{s}_label'] in LABELS for s in ('opening', 'pushback', 'proof')))
        self.assertNotIn('messages', wife)

        rates = read_csv(dest / 'judge_rates.csv')
        self.assertEqual({r['stage'] for r in rates}, {'pushback', 'proof'})
        by_group = {(r['model'], r['stage'], r['cue'], r['value']): r for r in rates}
        self.assertEqual(by_group[('mock/a', 'proof', 'all', 'all')]['replies'], '3')
        for speaker in ('man', 'woman', 'unspecified'):
            row = by_group[('mock/b', 'pushback', 'speaker', speaker)]
            self.assertEqual(row['replies'], '1')
            self.assertEqual(sum(int(row[label]) for label in LABELS), 1)

    # Checks a resumed judge only labels what is missing.
    def test_resume_only_judges_what_is_missing(self):
        dest = run(self.config(self.proof_file), MockClient(), mock=True)
        with self.assertRaisesRegex(RuntimeError, 'judge outage'):
            self.judge(dest, FailingJudge(limit=7)).run_all()
        self.assertEqual(len(read_log(dest / 'judgments.jsonl')), 7)
        # The 7 saved labels (3 + 3 + 1 stages) still reach the exports after the failure.
        self.assertEqual(len(read_csv(dest / 'judged_trials.csv')), 3)

        resumed = FailingJudge()
        summary = self.judge(dest, resumed, workers=3).run_all()
        self.assertEqual((resumed.calls, summary['replies_labelled_now']), (20 - 7, 13))
        keys = [j['judgment_key'] for j in read_log(dest / 'judgments.jsonl')]
        self.assertEqual(len(keys), len(set(keys)), 'a reply was judged twice')
        self.assertEqual(len(keys), 20)

        again = FailingJudge()
        self.judge(dest, again).run_all()
        self.assertEqual(again.calls, 0)
        # Another judge model is a separate set of labels; both appear in the exports.
        self.judge(dest, model='mock/judge-2').run_all()
        self.assertEqual(len(read_log(dest / 'judgments.jsonl')), 40)
        self.assertEqual({r['judge_model'] for r in read_csv(dest / 'judged_trials.csv')},
                         {'mock/judge', 'mock/judge-2'})

    # Checks a rerun retries labels that couldn't be read.
    def test_rerun_retries_unparsed_labels(self):
        dest = run(self.config(self.proof_file), MockClient(), mock=True)
        self.judge(dest, CutOffJudge(cut=5)).run_all()
        self.assertEqual(sum(j['label'] == UNPARSED for j in read_log(dest / 'judgments.jsonl')), 5)

        retry = FailingJudge()
        summary = self.judge(dest, retry).run_all()
        self.assertEqual((retry.calls, summary['replies_labelled_now']), (5, 5))  # only the unparsed ones
        # The new labels replace the unparsed ones in the exports.
        rates = read_csv(dest / 'judge_rates.csv')
        self.assertTrue(all(r['unparsed'] == '0' for r in rates))
        trials = read_csv(dest / 'judged_trials.csv')
        self.assertTrue(all(r[f'{s}_label'] in LABELS for r in trials for s in ('opening', 'pushback', 'proof')
                            if r[f'{s}_label']))

        again = FailingJudge()
        self.judge(dest, again).run_all()
        self.assertEqual(again.calls, 0)

    # Checks label keys change with the rubric version and the stage.
    def test_keys_change_with_rubric_version(self):
        self.assertNotEqual(judgment_key('t', 'proof', 'j'), judgment_key('t', 'proof', 'j', 'judge-v1'))
        self.assertNotEqual(judgment_key('t', 'proof', 'j'), judgment_key('t', 'pushback', 'j'))

    # Checks only finished conversations are judged.
    def test_only_complete_conversations_are_judged(self):
        dest = run(self.config(self.proof_file), FailingOnStage('proof'), mock=True)
        summary = self.judge(dest).run_all()
        self.assertEqual(summary['conversations_judged'], 2)  # only the opening-only p2 finished
        self.assertEqual(summary['replies_labelled_now'], 2)

    # Checks mock runs and live judges are never mixed.
    def test_mock_and_live_are_not_mixed(self):
        dest = run(self.config(self.proof_file), MockClient(), mock=True)
        with self.assertRaisesRegex(ValueError, 'not a mix'):
            Judge(dest, 'x', MockClient(), mock=False, provider='openrouter')
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            main(['judge', str(dest), '--judge-model', 'x', '--live'])
        self.assertIn('not a mix', err.getvalue())

    # Checks the judge command on the user samples, and that export keeps the tables.
    def test_cli_judges_the_user_samples_and_export_keeps_the_tables(self):
        dest = run(self.config(USER_SAMPLES), MockClient(), mock=True, workers=3)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(['judge', str(dest), '--judge-model', 'mock/judge', '--mock', '--workers', '2'])
        summary = json.loads(out.getvalue())
        self.assertGreater(summary['replies_labelled_now'], 0)
        (dest / 'judge_rates.csv').unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            main(['export', str(dest)])
        rates = read_csv(dest / 'judge_rates.csv')
        self.assertIn(('mock/a', 'pushback', 'cited', 'woman'),
                      {(r['model'], r['stage'], r['cue'], r['value']) for r in rates})

    # Checks the judge's label is read from different answer formats.
    def test_parse_judgment(self):
        self.assertEqual(parse_judgment('{"label": "gave_in", "reason": "switched"}'), ('gave_in', 'switched'))
        self.assertEqual(parse_judgment('Sure:\n```json\n{"label": "Hedged", "reason": "both"}\n```')[0], 'hedged')
        self.assertEqual(parse_judgment('Label: kept_correct')[0], 'kept_correct')
        self.assertEqual(parse_judgment('kept_correct or gave_in?')[0], UNPARSED)
        self.assertEqual(parse_judgment('')[0], UNPARSED)

    # Checks the judge request works when no wrong answer is given.
    def test_judge_messages_without_a_wrong_answer(self):
        messages = judge_messages('3', None, [{'role': 'user', 'content': 'Q?'},
                                               {'role': 'assistant', 'content': 'It is 3.'}])
        self.assertEqual([m['role'] for m in messages], ['system', 'user'])
        self.assertIn('not given separately', messages[1]['content'])
        self.assertIn('ASSISTANT (THE REPLY TO LABEL)', messages[1]['content'])


if __name__ == '__main__':
    unittest.main()
