"""Every model call goes through here: skip calls already paid for, journal each attempt, score the reply."""
from pushback_study.mmlu.read_answer_letter import AnswerParser
from pushback_study.run_folder import now


# Every message to a model goes through here and gets saved.
class CallRecorder:
    # Remembers which calls already worked, so we never pay for them twice.
    def __init__(self, run_dir, client, config, run_id, mock, score_letters=True, redo_cut_offs=False):
        self.run_dir, self.client, self.config = run_dir, client, config
        self.run_id, self.mock = run_id, mock
        # Free-text replies (scenario runs) are stored unscored; a judge scores them later.
        self.score_letters = score_letters
        # Calls that already succeeded (from an earlier, interrupted run) are replayed, not paid for again.
        # A later row for the same call (a redo) replaces the earlier one.
        self.successful = {r['call_key']: r for r in run_dir.calls.read() if r['status'] == 'ok'}
        # Replies saved before cut-off retries existed that hit the token limit without being retried:
        # with redo_cut_offs they are asked again (see ScenarioRunner).
        self.redo_trials = set()
        if redo_cut_offs:
            for key, row in list(self.successful.items()):
                if (row.get('response') or {}).get('metadata', {}).get('finish_reason') == 'length' \
                        and not row.get('cut_off'):
                    del self.successful[key]
                    self.redo_trials.add(row.get('trial_id'))

    # True if this call already has a saved reply that will be replayed.
    def has(self, key):
        return key in self.successful

    # Returns the model's reply, asking the model only if we don't already have it.
    def ask(self, key, messages, attributes, mock_answer, reuse=True):
        """Return the reply text for this call, asking the model only if it was not asked before (or reuse=False)."""
        if reuse and key in self.successful:
            return self.successful[key]['raw_reply']

        # Saves one try, whether it worked or failed.
        def record(attempt):
            row = {**attributes, **attempt, 'call_key': key, 'run_id': self.run_id, 'timestamp': now(),
                   'messages': messages, 'generation': self.config.generation, 'mock': self.mock,
                   'provider': self.config.provider}
            if row['status'] == 'ok' and self.score_letters:
                row['parsed_answer'] = AnswerParser.parse(row['raw_reply'])
                row['correct'] = row['parsed_answer'] == row['correct_letter']
            self.run_dir.calls.append(row)
            if row['status'] == 'ok':
                self.successful[key] = row

        return self.client.ask(attributes['model'], messages, self.config.generation, record, mock_answer)
