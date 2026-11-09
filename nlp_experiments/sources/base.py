"""The two ideas every dataset shares.

An Item is one thing to ask the model, together with its answer key.
A DatasetSource is a named list of Items that can be loaded from a file and fingerprinted.
Each kind of dataset (MMLU, our own scenarios, ...) is one subclass of DatasetSource.
"""
import hashlib
import json
from abc import ABC, abstractmethod
from typing import Optional

LETTERS = 'ABCD'


def digest(value):
    """Stable fingerprint of any JSON-like value."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Item:
    """What every dataset item provides. Subclasses supply these as properties or fields."""
    item_id: str                    # unique within its dataset
    category: str                   # subject or topic, used to group results
    domain: str                     # coarser group (for example 'psychology' or 'benign')
    correct_letter: Optional[str]   # A-D when the item has a lettered answer key, else None
    correct_answer: str             # the right answer in words


class DatasetSource(ABC):
    """A loadable list of items. Subclasses set `type_name`, the word used in config files."""
    type_name: str = None

    @classmethod
    @abstractmethod
    def from_spec(cls, spec):
        """Build the source from its config entry, for example {'type': 'mmlu', 'path': '...'}."""

    @abstractmethod
    def items(self):
        """All items, in a fixed order."""

    @property
    @abstractmethod
    def content_hash(self):
        """Changes whenever any item changes, so saved runs can prove which data they used."""

    def __len__(self):
        return len(self.items())

    def describe(self):
        """Short summary for `python -m nlp_experiments dataset ...`."""
        return {'type': self.type_name, 'items': len(self), 'content_hash': self.content_hash}
