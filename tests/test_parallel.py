import threading
import time

from factories import make_facts

from est01.app.pipeline import assess, assess_all
from est01.core.domain import Criterion
from est01.extraction.base import Extraction, Usage
from est01.infra.data import load_notes


class SlowExtractor:
    """Simulates network latency and records how many calls overlap."""

    def __init__(self, delay=0.05):
        self.delay = delay
        self._lock = threading.Lock()
        self._active = 0
        self.max_active = 0

    def extract(self, sentences):
        with self._lock:
            self._active += 1
            self.max_active = max(self.max_active, self._active)
        time.sleep(self.delay)
        with self._lock:
            self._active -= 1
        return Extraction(facts=make_facts(), usage=Usage(input_tokens=10, output_tokens=5))


def test_assess_all_runs_calls_in_parallel():
    notes = load_notes()
    extractor = SlowExtractor()
    assess_all(notes, extractor, workers=8)
    assert extractor.max_active > 1


def test_assess_all_keeps_note_order_and_matches_sequential_results():
    notes = load_notes()
    parallel = assess_all(notes, SlowExtractor(delay=0.01), workers=8)
    sequential = {i: assess(n, SlowExtractor(delay=0.0)) for i, n in notes.items()}
    assert list(parallel) == list(notes)
    for note_id in notes:
        assert parallel[note_id].outcome is sequential[note_id].outcome
        assert (
            parallel[note_id].results[Criterion.EDAD] == sequential[note_id].results[Criterion.EDAD]
        )


def test_one_worker_never_overlaps_calls():
    extractor = SlowExtractor(delay=0.001)
    assess_all(dict(list(load_notes().items())[:5]), extractor, workers=1)
    assert extractor.max_active == 1


def test_assess_all_reports_progress_once_per_note():
    notes = load_notes()
    seen = []
    assess_all(notes, SlowExtractor(delay=0.001), workers=8, on_progress=lambda *a: seen.append(a))
    assert len(seen) == len(notes)
    assert sorted(done for done, _ in seen) == list(range(1, len(notes) + 1))
    assert {total for _, total in seen} == {len(notes)}
