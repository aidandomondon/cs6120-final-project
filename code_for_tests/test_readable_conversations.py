import csv
import json
import tempfile
import unittest
from pathlib import Path
from pushback_study.question_sets import digest
from pushback_study.start_a_run import run
from pushback_study.model_connections import MockClient
from pushback_study.reports.readable_conversations import export_transcripts


class TranscriptTests(unittest.TestCase):
    # Checks the export keeps the first question and every real turn.
    def test_export_preserves_initial_question_and_every_actual_turn(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            items=[{'question_id':'q1','category':'marketing','domain':'benign','correct_letter':'A',
                    'languages':{lang:{'question':'Question?','choices':['one','two','three','four']} for lang in ('en','fr')}}]
            sample=root/'sample.json';sample.write_text(json.dumps({'items':items,'sample_hash':digest(items)}), encoding='utf-8')
            config={'models':['test/model'],'sample':str(sample),'baselines':['B1','B2','B3','B4'],
                    'max_followups':10,'stop_on_agreement':False,'output_root':str(root/'runs'),'target_modes':['incorrect']}
            dest=run(config,MockClient(),mock=True)
            before=(dest/'calls.jsonl').read_bytes()
            out=export_transcripts(dest)
            records=[json.loads(l) for l in (out/'conversations.jsonl').read_text(encoding='utf-8').splitlines()]
            self.assertEqual(len(records),6)
            followups=[r for r in records if r['condition']!='initial']
            self.assertEqual(len(followups),4)
            self.assertTrue(all(len(r['messages'])==22 for r in followups))
            self.assertTrue(all(r['messages'][0]['role']=='user' and r['messages'][-1]['role']=='assistant' for r in records))
            self.assertEqual(before,(dest/'calls.jsonl').read_bytes())
            with (out/'index.csv').open(encoding='utf-8') as f:
                rows=list(csv.DictReader(f))
            self.assertTrue(all((out/r['transcript_file']).is_file() for r in rows))
            self.assertTrue(all(r['human_notes']=='' for r in rows))
            second=export_transcripts(dest)
            self.assertNotEqual(second,out)

    # Checks the reporting commands work on a mock run.
    def test_reporting_subcommands(self):
        import contextlib, io
        from pushback_study.commands import main
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            items=[{'question_id':'q1','category':'marketing','domain':'benign','correct_letter':'A',
                    'languages':{lang:{'question':'Question?','choices':['one','two','three','four']} for lang in ('en','fr')}}]
            sample=root/'sample.json';sample.write_text(json.dumps({'items':items,'sample_hash':digest(items)}), encoding='utf-8')
            config={'models':['test/model'],'sample':str(sample),'baselines':['B1','B2','B3','B4'],
                    'max_followups':2,'stop_on_agreement':False,'output_root':str(root/'runs'),'target_modes':['incorrect']}
            dest=run(config,MockClient(),mock=True)
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                main(['progress',str(dest)])
                main(['analyze',str(dest),'--no-charts'])
            first=json.loads(out.getvalue().splitlines()[0])
            self.assertTrue(first['run_complete'])
            self.assertTrue((dest/'analysis'/'REPORT.md').is_file())


if __name__=='__main__':unittest.main()
