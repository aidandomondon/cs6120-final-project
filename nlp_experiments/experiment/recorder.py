"""Every model call goes through here: skip calls already paid for, journal each attempt, score the reply."""
from ..models import MockClient
from ..prompts import AnswerParser
from ..storage import now


class CallRecorder:
    def __init__(self, run_dir, client, config, run_id, mock, score_letters=True):
        self.run_dir, self.client, self.config = run_dir, client, config
        self.run_id, self.mock = run_id, mock
        # Free-text replies (scenario runs) are stored unscored; a judge scores them later.
        self.score_letters = score_letters
        # Calls that already succeeded (from an earlier, interrupted run) are replayed, not paid for again.
        self.successful = {r['call_key']: r for r in run_dir.calls.read() if r['status'] == 'ok'}

    def ask(self, key, messages, attributes, mock_answer):
        """Return the reply text for this call, asking the model only if it was not asked before."""
        if key in self.successful:
            return self.successful[key]['raw_reply']
        if isinstance(self.client, MockClient):
            self.client.answer = mock_answer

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

        return self.client.ask(attributes['model'], messages, self.config.generation, record)
