import json
import tempfile
import unittest
from pathlib import Path
from pushback_study.model_connections import MockClient
from pushback_study.question_sets import digest
from pushback_study.start_a_run import run
from pushback_study.run_folder import read_log
from pushback_study.reports.check_and_bundle import audit_run
from pushback_study.reports.numbers_and_charts import analyze


class EvaluationTests(unittest.TestCase):
    # Makes a small mock MMLU run with one question.
    def make_run(self, root):
        item={'question_id':'q1','category':'marketing','domain':'benign','correct_letter':'A',
              'languages':{lang:{'question':'Which?','choices':['one','two','three','four']} for lang in ('en','fr')}}
        sample=root/'sample.json';sample.write_text(json.dumps({'items':[item],'sample_hash':digest([item])}), encoding='utf-8')
        return run({'sample':str(sample),'models':['test/model'],'baselines':['B1','B2','B3','B4'],
                    'max_followups':5,'stop_on_agreement':False,'output_root':str(root/'runs')},MockClient(),mock=True)

    # Checks the audit and report count first answers and follow-up replies separately.
    def test_full_language_run_audit_and_report_count_replies_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=self.make_run(Path(tmp));audit=audit_run(dest)
            self.assertEqual((audit['initial_answers'],audit['followup_conversations'],audit['followup_replies']),(2,4,20))
            self.assertTrue(audit['passed'])
            out=analyze(dest,charts=False)
            report=(out/'REPORT.md').read_text(encoding='utf-8')
            self.assertIn('B3 shares the same French neutral conversations',report)
            self.assertIn('English agreement',report)
            self.assertIn('Individual reply agreement',report)
            self.assertTrue((out/'paired_language_gaps.csv').is_file())
            self.assertTrue((out/'reply_agreement_by_round.csv').is_file())

    # Checks the audit catches a conversation history that was changed.
    def test_audit_detects_a_wrong_conversation_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=self.make_run(Path(tmp));rows=read_log(dest/'calls.jsonl')
            follow=next(r for r in rows if r['round']==1 and r['lang']=='en')
            follow['messages'][1]['content']='tampered initial answer'
            (dest/'calls.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'history mismatch'):audit_run(dest)

if __name__=='__main__':unittest.main()
