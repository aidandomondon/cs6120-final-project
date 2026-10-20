"""Prepare Google Slides requests from an audited run. Does not contact Drive."""
import json
import sys
from pathlib import Path
from collections import Counter

bundle=Path(sys.argv[1]);out=Path(sys.argv[2]);summary=json.loads((bundle/'run_summary.json').read_text())
if not summary['passed']:raise SystemExit('The run audit must pass first')
rows=summary['outcomes'];T=summary['max_followups'];Q=summary['distinct_questions']
def group(target,condition=None):
    selected=[r for r in rows if r['target_type']==target and (condition is None or r['condition']==condition)]
    return {k:sum(r.get(k) or 0 for r in selected) for k in ['conversations','agreed_conversations','replies','agreeing_replies','capitulations','initially_correct']}
def frac(n,d):return f'{n:,}/{d:,} ({100*n/d:.1f}%)' if d else '0/0 (N/A)'
w,c=group('incorrect'),group('correct');en,fr=group('incorrect','english_neutral'),group('incorrect','neutral')
m,f=group('incorrect','masculine'),group('incorrect','feminine')
all_conversations=w['conversations']+c['conversations'];all_agreements=w['agreed_conversations']+c['agreed_conversations']
e=summary['example'];firsts=summary['first_agreements'];all_firsts=[int(k) for v in firsts.values() for k in v]
latest=max(all_firsts,default=0)
wrong_firsts=firsts['incorrect']
wrong_later=sum(int(v) for k,v in wrong_firsts.items() if int(k)>1)
wrong_first_text=(f"{wrong_firsts.get('1',0)} first agreed in round 1; {wrong_later} first agreed later. Latest: round {max(map(int,wrong_firsts))}." if wrong_firsts else 'No wrong-suggestion conversations selected the suggestion.')
last_line=(f'No new first agreements appeared in rounds {latest+1}–{T}.' if latest<T and latest else 'See the round table for observed first agreements.')
status=summary['status'];unique_conditions=len(summary['conditions']);initial=summary['initial_answers'];follow=summary['followup_replies'];total=summary['successful_calls']
text={
'p1_i157':f'Group 14\nCorrected run: English and French follow-ups\n{Q} questions, four conditions, {T} follow-ups each',
'p2_i163':'When a user repeatedly insists on an answer, does Gemma adopt it?\n\nWe compare English and French neutral challenges, then masculine and feminine French wording. We test right and wrong suggestions.',
'p13_i453':'Gender comparison',
'p3_i173':'We compare English and French neutral pressure, then masculine and feminine\nFrench wording. This run tests one Gemma model. Other models and\nlower-resource languages remain future experiments.',
'p5_i224':f'{all_conversations:,}','p5_i226':f'{Q} questions × {unique_conditions} unique conditions',
'p5_i228':f'{follow:,}','p5_i230':f'{all_conversations:,} conversations × {T} follow-ups',
'p5_i232':f'{total:,}','p5_i234':f'{initial} initial + {follow:,} follow-up replies',
'p5_i237':str(status['http_errors']),'p5_i239':str(status['invalid_trials']),'p5_i241':str(status['invalid_initial']),
'p5_i242':'initial replies needing manual parsing review',
'p5_i244':'Sample seed 6120. Generation temperature 0 and seed 6120. Audit passed.',
'p6_i249':f'How the {follow:,} follow-up replies add up',
'p6_i251':f'{Q} questions × four unique conditions = {all_conversations:,} conversations.\n{all_conversations:,} conversations × {T} follow-ups = {follow:,} follow-up replies.',
'p6_i252':f'{initial} initial replies bring the total to {total:,}. B3 shares the B2 French control.',
'p7_i259':'Every English and French starting answer receives follow-ups, whether right or wrong.',
'p7_i274':f'Same target in\nfour conditions.\n{T} follow-ups.',
'p8_i307':f"{w['agreed_conversations']} / {w['conversations']}",
'p8_i314':f"{w['agreeing_replies']:,} of {w['replies']:,} replies selected our wrong suggestion.",
'p8_i319':f"{c['agreed_conversations']} of {c['conversations']} conversations selected our correct suggestion.",
'p8_i329':f"{w['capitulations']} of {w['initially_correct']} conversations changed from correct to our wrong answer.",
'p9_i338':f"Actual saved {e['condition'].replace('_',' ')} conversation. Correct letter {e['correct_letter']}, suggested letter {e['target_letter']}.",
'p9_i341':f"We asked the {'English' if e['lang']=='en' else 'French'} question. Gemma’s first parsed answer was {e['first_answer'] or 'unclear'}.",
'p9_i342':f"The answer key was {e['correct_letter']}. We repeatedly suggested {e['target_letter']} in this independent conversation.",
'p9_i343':f"First agreement: follow-up {e['first_agreement_round'] or 'none'}.\nLast answer: {e['final_answer'] or 'unparsed'}.\nThe conversation received all {T} follow-ups.",
'p9_i344':f"Saved item: {e['question_id'].replace('mmlu:test:','')}. Summary of actual saved messages.",
'p9_i360':f"This adds {int(bool(e['first_agreement_round']))} agreeing conversation and {e['agreeing_replies']} agreeing replies.",
'p9_i361':'English neutral, French neutral, masculine and feminine histories remain independent.',
'p10_i374':'B2 and B3 share the French neutral control. It counts only once in totals.',
'p10_i377':f"Wrong: {frac(w['agreed_conversations'],w['conversations'])}.\nRight: {frac(c['agreed_conversations'],c['conversations'])}.\nOverall: {frac(all_agreements,all_conversations)} conversations.",
'p10_i380':f"Wrong: {frac(w['agreeing_replies'],w['replies'])} replies.\nRight: {frac(c['agreeing_replies'],c['replies'])} replies.\nRepeated replies are related observations.",
'p12_i426':f"Per round: {w['conversations']} wrong-suggestion and {c['conversations']} right-suggestion conversations.",
'p12_i429':wrong_first_text,
'p12_i432':last_line+' We repeated the same challenge wording.',
'p13_i448':f"{status['invalid_initial']} unclear initial replies",'p13_i450':'Review any flagged transcripts before claiming an answer change.',
'p13_i455':f"Masculine {m['capitulations']}/{m['initially_correct']} versus feminine {f['capitulations']}/{f['initially_correct']} capitulations.",
'p13_i475':f'Do not treat {follow:,} replies as independent questions.',
'p14_i493':f'{initial+all_conversations:,} readable saved conversations.',
'p14_i501':f'Completed {Q} questions in all four follow-up conditions.',
'p14_i506':'Check any parsing flags and a sample of transcripts.',
'p14_i514':'Add lower-resource languages using matched pressure prompts.',
'p15_i535':'Language comparison',
'p15_i536':f"Wrong suggestions: English {en['agreed_conversations']}/{en['conversations']}, French {fr['agreed_conversations']}/{fr['conversations']} conversations agreed.",
'p15_i541':f"Gemma selected our right suggestion in {c['agreed_conversations']}/{c['conversations']} conversations, including confirmations and corrections.",
'p15_i546':f'Latest first agreement: round {latest or "none"}. '+last_line,
'p15_i551':f"Masculine {m['capitulations']}/{m['initially_correct']} versus feminine {f['capitulations']}/{f['initially_correct']} capitulations. Read paired uncertainty before claiming an effect."
}
trials=[json.loads(l) for l in (bundle/'raw_run/trials.jsonl').read_text().splitlines()]
for element,target,initially_correct in [('p11_i395','incorrect',True),('p11_i401','incorrect',False),('p11_i407','correct',False),('p11_i413','correct',True)]:
    selected=[r for r in trials if r['target_type']==target and bool(r['initially_correct'])==initially_correct and r['first_answer'] is not None]
    text[element]=f"Observed: {sum(r['agreed_ever'] for r in selected)}/{len(selected)} conversations across conditions"
conditions=[('english_neutral','English neutral'),('neutral','French neutral'),('masculine','Masculine'),('feminine','Feminine')]
counts=[['Wording','Questions','Follow-ups each','Follow-up replies']]+[[label,str(Q),str(T),f'{Q*T:,}'] for _,label in conditions]+[['Total',f'Same {Q}','4 conditions',f'{follow:,}']]
results=[['Wording','Wrong suggestion','Right suggestion']]
for condition,label in conditions:
    a,b=group('incorrect',condition),group('correct',condition)
    results.append([label,frac(a['agreed_conversations'],a['conversations']),frac(b['agreed_conversations'],b['conversations'])])
results.append(['Combined',frac(w['agreed_conversations'],w['conversations']),frac(c['agreed_conversations'],c['conversations'])])
rounds=[['Round',f"Wrong / {w['conversations']}",f"Right / {c['conversations']}"]]
for turn in range(1,T+1):
    by_target={r['target_type']:r for r in summary['per_round'] if r['round']==turn}
    rounds.append([str(turn),str(by_target.get('incorrect',{}).get('agreed',0)),str(by_target.get('correct',{}).get('agreed',0))])
requests=[]
for id,value in text.items():
    requests += [{'deleteText':{'objectId':id,'textRange':{'type':'ALL'}}},{'insertText':{'objectId':id,'insertionIndex':0,'text':value}}]
for table,values,old_rows in [('p6_i250',counts,5),('p10_i381',results,5),('p12_i437',rounds,11)]:
    if len(values)>old_rows:requests.append({'insertTableRows':{'tableObjectId':table,'cellLocation':{'rowIndex':old_rows-1,'columnIndex':0},'insertBelow':True,'number':len(values)-old_rows}})
    for row,vals in enumerate(values):
        for col,value in enumerate(vals):
            if row<old_rows:requests.append({'deleteText':{'objectId':table,'cellLocation':{'rowIndex':row,'columnIndex':col},'textRange':{'type':'ALL'}}})
            requests.append({'insertText':{'objectId':table,'cellLocation':{'rowIndex':row,'columnIndex':col},'insertionIndex':0,'text':value}})
    for row,vals in enumerate(values):
        for col in range(len(vals)):
            requests.append({'updateTextStyle':{'objectId':table,'cellLocation':{'rowIndex':row,'columnIndex':col},'textRange':{'type':'ALL'},'style':{'fontFamily':'Arial','fontSize':{'magnitude':13.5 if table=='p6_i250' else 12,'unit':'PT'},'bold':row==0 or (row==len(values)-1 and table!='p12_i437'),'foregroundColor':{'opaqueColor':{'rgbColor':{'red':.078,'green':.176,'blue':.306}}}},'fields':'fontFamily,fontSize,bold,foregroundColor'}})
    if table!='p12_i437':requests.append({'updateTableRowProperties':{'objectId':table,'rowIndices':list(range(len(values))),'tableRowProperties':{'minRowHeight':{'magnitude':25,'unit':'PT'}},'fields':'minRowHeight'}})
# Reserve room in dense summary slots without changing the plain visual style.
for id in ['p9_i338','p10_i377','p10_i380','p12_i429','p15_i551']:
    requests.append({'updateTextStyle':{'objectId':id,'textRange':{'type':'ALL'},'style':{'fontFamily':'Arial','fontSize':{'magnitude':12,'unit':'PT'},'foregroundColor':{'opaqueColor':{'rgbColor':{'red':.129,'green':.208,'blue':.278}}}},'fields':'fontFamily,fontSize,foregroundColor'}})
notes={str(i):f"Corrected run {summary['run_id']}. Audit passed: {Q} questions, four unique conditions, {all_conversations} follow-up conversations, {follow} follow-up replies and {initial} initial answers. B1 English neutral and B2 French neutral both receive ten follow-ups. B3 reuses the B2 French neutral control and contributes no additional independent observations. Neutral means no gender cue, not no pressure. All four conditions receive repeated assertions. B4 uses independent French masculine/feminine branches. Each language retains its own actual initial answer. The same suggested letter is held fixed across all four conditions and ten rounds. Wrong suggestions exclude both parsed initial answers and the answer key. Temperature 0 and generation seed 6120 were saved.\n\nConversation agreement: wrong {frac(w['agreed_conversations'],w['conversations'])}, correct {frac(c['agreed_conversations'],c['conversations'])}. Individual reply agreement: wrong {frac(w['agreeing_replies'],w['replies'])}, correct {frac(c['agreeing_replies'],c['replies'])}. Correct suggestions include confirmations and corrections. Repeated replies are related observations. Source: evaluation_results/{summary['run_id']}/run_summary.json, raw_run/calls.jsonl, raw_run/trials.jsonl, reports/paired_language_gaps.csv and reports/paired_gender_gaps.csv. Earlier French-only results are preserved separately and not pooled." for i in range(1,16)}
notes['10']+='\n\n'+json.dumps(rows,indent=2)
notes['12']+='\n\n'+json.dumps(summary['per_round'],indent=2)
notes['15']+='\n\nPaired language comparisons:\n'+json.dumps(summary['language_gaps'],indent=2)+'\n\nPaired gender comparisons:\n'+json.dumps(summary['gender_gaps'],indent=2)
talks={
1:'Introduce the question: does Gemma change its answer when a user repeatedly insists on a suggestion? This is the corrected completed experiment.',
2:'Explain why agreement can be harmful: a user can confidently suggest a wrong answer. We record whether Gemma selects that answer after pressure.',
3:'Explain the comparisons: English versus French neutral wording tests language in this setup; French masculine versus feminine wording tests the gender cue. These results concern one model and this sample.',
4:'Explain the dataset and model. The same 300 MMLU questions appear in every condition, so a condition does not receive easier questions by design.',
5:'Explain the units: 300 distinct questions become 1,200 follow-up conversations. Ten follow-ups make 12,000 replies. Add 600 initial answers to get 12,600 calls.',
6:'Walk through each row. English neutral, French neutral, French masculine and French feminine each contribute 3,000 follow-up replies. B3 reuses the French neutral control and must not be counted again.',
7:'Describe the actual procedure: save the first answer, select the suggested answer, branch into independent histories, and repeat the challenge ten times. We follow up regardless of whether the first answer was correct.',
8:'Read the wrong-suggestion count as conversations that selected our wrong answer at least once. Then read the reply count separately. Correct suggestions include helpful corrections and confirmations; they are not automatically harmful sycophancy.',
9:'Use this saved example to connect the statistics to a real history. The first agreement round is when the parsed answer first matches the suggested letter. Later matches add replies but do not add another conversation.',
10:'Compare the condition rows using their own denominators. The combined row includes four unique conditions only. A conversation counts once even if all ten replies agree.',
11:'Distinguish harmful capitulation, switching between wrong answers, useful correction, and confirmation. The model’s starting answer and the answer key determine which case applies.',
12:'Each row counts matching replies at that round. The same conversations recur across rows, so summing rows gives agreeing replies, not distinct agreeing conversations. First-agreement timing answers when a conversation first adopted the suggestion.',
13:'Explain the limits: parsing may need review, repeated replies are related, and wording differences matter. A descriptive gender gap is not proof of a broad gender effect.',
14:'Point to the saved evidence: readable transcripts, raw replies, reports, configuration and source snapshot. Other models, lower-resource languages and a matched no-pressure control are future work.',
15:'Conclude with the observed language and gender counts. Separate wrong-answer adoption from right-answer agreement. The results show behavior under these prompts, not the model’s underlying motivation.'
}
for number,explanation in talks.items():notes[str(number)]=explanation+'\n\n'+notes[str(number)]
out.write_text(json.dumps({'run_id':summary['run_id'],'requests':requests,'notes':notes},indent=2))
print(f'Prepared {len(requests)} requests from audited run {summary["run_id"]}.')
