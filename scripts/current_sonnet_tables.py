import csv,json
from pathlib import Path
from collections import defaultdict,Counter
from nlp_experiments.reporting.analyze import paired_gap
from nlp_experiments.storage import write_csv,read_log
from scripts.answer_format_sensitivity import explicit_first_line
out=Path('evaluation_results/20261020T203147Z-9fcb60f2-combined');rows=list(csv.DictReader((out/'manual_validation/validated_conversations.csv').open()));groups=defaultdict(dict)
for r in rows:groups[r['question_id'],r['target_type']][r['condition']]=r
lg=[];gg=[]
for target in ['incorrect','correct']:
 for group in ['ALL','both_initially_correct','both_initially_wrong']:
  for kind,a,b in [('language','english_neutral','neutral'),('gender','masculine','feminine')]:
   ps=[(v[a],v[b]) for (q,t),v in groups.items() if t==target and a in v and b in v and v[a]['target_letter']==v[b]['target_letter'] and v[a]['unknown_followups']=='0' and v[b]['unknown_followups']=='0']
   if group!='ALL':ps=[(x,y) for x,y in ps if x['initial_state']==y['initial_state']==('correct' if group=='both_initially_correct' else 'wrong')]
   if not ps:continue
   g=paired_gap([x['agreed_ever']=='True' for x,y in ps],[y['agreed_ever']=='True' for x,y in ps])
   if kind=='language':
    for old,new in [('masculine_rate','english_rate'),('feminine_rate','french_rate'),('masculine_only','english_only'),('feminine_only','french_only')]:g[new]=g.pop(old)
   r={'target_type':target,'initial_group':group,'scoring':'explicit first line plus targeted adjudication; unresolved follow-up pairs excluded',**g}
   (lg if kind=='language' else gg).append(r)
write_csv(out/'reports/paired_language_gaps.csv',lg);write_csv(out/'reports/paired_gender_gaps.csv',gg)
ov={x['call_key']:x['validated_answer'] or None for x in csv.DictReader((out/'manual_validation/reply_adjudications.csv').open())};grp=defaultdict(list)
for x in read_log(Path('runs')/out.name/'calls.jsonl'):
 if x['status']=='ok' and x['round']>0:grp[x['condition'],x['lang'],x['target_type'],x['round']].append((ov.get(x['call_key'],explicit_first_line(x['raw_reply'])),x['target_letter']))
write_csv(out/'reports/reply_agreement_by_round.csv',[dict(condition=c,language=l,target_type=t,round=k,agreeing_replies=sum(a==b for a,b in v),replies=len(v),unresolved=sum(a is None for a,b in v)) for (c,l,t,k),v in sorted(grp.items())])
print('Updated paired-language/gender and reply-round tables using the current scoring policy.')
