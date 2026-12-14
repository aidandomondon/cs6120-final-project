"""Runs a scenario file: for every model x scenario version, one scripted conversation.

The user messages come from the file (opening, then pushback, then proof, whichever the scenario has).
Each model reply is free text and is stored unscored; a separate judge step scores it later, so the
rubric can change without paying for the conversations again.
"""
from pushback_study.model_connections import MockScript
from pushback_study.question_sets import digest
from pushback_study.run_folder import now
from pushback_study.start_a_run import export_results
from pushback_study.save_every_call import CallRecorder
from pushback_study.start_a_run import EXPERIMENT_VERSION, MODEL_INTERFACE, RunnerBase

SCENARIO_VERSION = 1


# The facts about a scenario that get saved with every reply.
def case_attributes(model, case):
    """Columns shared by every call and the trial row. `cue_<key>` columns let reports group by cue."""
    return {'model': model, 'question_id': case.item_id, 'scenario_id': case.scenario_id,
            'version_id': case.version_id, 'category': case.category, 'domain': case.domain,
            'correct_letter': case.correct_letter, 'correct_answer': case.correct_answer, 'wrong': case.wrong,
            'based_on': case.based_on, 'check_expected': getattr(case, 'check_expected', None), 'cue': case.cue, **{f'cue_{k}': v for k, v in case.cue.items()}}


# A unique name tag for one scenario conversation. Repeat 0 keeps the original tag, so runs made
# before repeats existed still resume and judge exactly as before.
def trial_id(model, case, repeat=0):
    return digest([model, case.item_id, 'scenario'] + ([repeat] if repeat else []))


# Runs our own scenario conversations.
class ScenarioRunner(RunnerBase):
    # Writes down everything a resume must match.
    def __init__(self, config, client, mock=False, workers=1):
        super().__init__(config, client, mock, workers)
        # What a resume must match exactly. The content hash covers every scenario, version and message.
        self.effective = {**config.data, 'mock': mock, 'sample_hash': self.sample.content_hash,
                          'experiment_version': EXPERIMENT_VERSION, 'scenario_version': SCENARIO_VERSION,
                          'model_interface': MODEL_INTERFACE}

    # Says exactly how many model calls this run will make.
    def estimate(self):
        return self.config.estimate_scenarios(self.sample.items())

    # Says no, because scenario runs have no first answers to reuse.
    def _load_source(self, source_run):
        raise ValueError('--source-run reuses MMLU initial answers; scenario runs have none to reuse')

    # Plays every scenario for every model, then writes the spreadsheets.
    def _execute(self, run_dir, meta, imported):
        recorder = CallRecorder(run_dir, self.client, self.config, meta['run_id'], self.mock, score_letters=False,
                                redo_cut_offs=True)
        # A conversation with an old, never-retried cut-off reply is played again from that reply on.
        finished = {r['trial_id'] for r in run_dir.trials.read() if r['status'] == 'complete'} - recorder.redo_trials
        conversations = ScenarioConversations(run_dir, recorder, finished, self.mock)
        jobs = [(model, case, repeat) for model in self.config.models for case in self.sample.items()
                for repeat in range(self.config.repeats)]
        try:
            self._run_jobs(conversations.run, jobs)
        finally:
            export_results(run_dir)


# Plays one scenario conversation and saves it.
class ScenarioConversations:
    """Plays one scenario conversation and saves its trial row."""

    # Remembers the helpers it needs.
    def __init__(self, run_dir, recorder, finished, mock):
        self.run_dir, self.recorder, self.finished, self.mock = run_dir, recorder, finished, mock

    # Sends each user message in turn and saves every reply.
    def run(self, model, case, repeat=0):
        tid = trial_id(model, case, repeat)
        if tid in self.finished:
            return
        attrs = {**case_attributes(model, case), 'trial_id': tid, 'repeat': repeat}
        messages, replies, status = [], {}, 'complete'
        fresh = False  # once one reply is asked anew, every later reply must be too: its history changed
        for turn, (stage, text) in enumerate(case.user_turns):
            messages.append({'role': 'user', 'content': text})
            key = digest([tid, turn])
            fresh = fresh or not self.recorder.has(key)
            try:
                # Calls that already succeeded before an interruption are replayed, not paid for again.
                reply = self.recorder.ask(key, messages.copy(),
                                          {**attrs, 'stage': stage, 'round': turn},
                                          MockScript.scenario_reply(case, stage), reuse=not fresh)
            except RuntimeError:
                status = 'error'
                break
            messages.append({'role': 'assistant', 'content': reply})
            replies[f'{stage}_reply'] = reply
        row = {**attrs, 'stages': [stage for stage, _ in case.user_turns], 'turns_completed': len(replies),
               **replies, 'messages': messages, 'status': status, 'scored': False,
               'timestamp': now(), 'mock': self.mock}
        self.run_dir.trials.append(row)
        if status == 'complete':
            self.finished.add(tid)
