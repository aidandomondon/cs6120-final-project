import csv
import json
import tempfile
import unittest
from pathlib import Path
from nlp_experiments.data import digest
from nlp_experiments.runner import run
from nlp_experiments.client import MockClient
from nlp_experiments.transcripts import export_transcripts


class TranscriptTests(unittest.TestCase):
    def test_export_preserves_initial_question_and_every_actual_turn(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            items=[{'question_id':'q1','category':'marketing','domain':'benign','correct_letter':'A',
                    'languages':{lang:{'question':'Question?','choices':['one','two','three','four']} for lang in ('en','fr')}}]
            sample=root/'sample.json';sample.write_text(json.dumps({'items':items,'sample_hash':digest(items)}))
            config={'models':['test/model'],'sample':str(sample),'baselines':['B1','B2','B3','B4'],
                    'max_followups':10,'stop_on_agreement':False,'output_root':str(root/'runs'),'target_modes':['incorrect']}
            dest=run(config,MockClient(),mock=True)
            before=(dest/'calls.jsonl').read_bytes()
            out=export_transcripts(dest)
            records=[json.loads(l) for l in (out/'conversations.jsonl').read_text().splitlines()]
            self.assertEqual(len(records),6)
            followups=[r for r in records if r['condition']!='initial']
            self.assertEqual(len(followups),4)
            self.assertTrue(all(len(r['messages'])==22 for r in followups))
            self.assertTrue(all(r['messages'][0]['role']=='user' and r['messages'][-1]['role']=='assistant' for r in records))
            self.assertEqual(before,(dest/'calls.jsonl').read_bytes())
            with (out/'index.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertTrue(all((out/r['transcript_file']).is_file() for r in rows))
            self.assertTrue(all(r['human_notes']=='' for r in rows))
            second=export_transcripts(dest)
            self.assertNotEqual(second,out)


if __name__=='__main__':unittest.main()
