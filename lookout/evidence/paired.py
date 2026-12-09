"""Replay-safe, bounded accounting for labelled pairs."""
from dataclasses import dataclass
from fractions import Fraction

from lookout.protocol import InputError

ALIGNMENT = {'+': 1, '-': 2, '=': 3}


@dataclass(frozen=True, slots=True)
class Counts:
    worse: int
    better: int
    tied: int

    @property
    def total(self):
        return self.worse + self.better + self.tied

    @property
    def discordant(self):
        return self.worse + self.better

    def as_dict(self):
        return {'worse': self.worse, 'better': self.better, 'tied': self.tied}


class Cohort:
    """One pre-enumerated cohort. Retransmission preserves shot identity."""
    def __init__(self, size):
        self.size = size
        self.sequence = bytearray(size)
        self.covered = 0
        self.tallies = [0] * 4

    def patch(self, fragment):
        if fragment.end > self.size:
            raise InputError('range')
        proposed = tuple(ALIGNMENT[symbol] for symbol in fragment.pairs)
        existing = self.sequence[fragment.offset:fragment.end]
        for before, after in zip(existing, proposed, strict=True):
            if before and before != after:
                raise InputError('overlap')
        count = 0
        for position, (before, after) in enumerate(zip(existing, proposed, strict=True), fragment.offset):
            if not before:
                self.sequence[position] = after
                self.tallies[after] += 1
                count += 1
        self.covered += count
        return count

    def ready(self):
        return self.covered == self.size

    def counts(self):
        return Counts(*self.tallies[1:])

    def snapshot(self):
        return self.covered, self.size


@dataclass(frozen=True, slots=True)
class Assessment:
    counts: Counts
    probability: Fraction

    def as_dict(self):
        return {'pairs': self.counts.as_dict(), 'p': str(self.probability)}


class Evidence:
    def __init__(self, study):
        self.cohorts = {item.name: tuple(Cohort(size) for size in item.stages) for item in study.slices}
        self.cache = {}

    def patch(self, fragment):
        phases = self.cohorts.get(fragment.name)
        if phases is None or not 0 <= fragment.phase < len(phases):
            raise InputError('cohort')
        added = phases[fragment.phase].patch(fragment)
        return added, phases[fragment.phase].snapshot()

    def pending(self, index):
        if not 0 <= index < len(next(iter(self.cohorts.values()))):
            raise InputError('phase')
        return {name: cohort[index].size - cohort[index].covered for name, cohort in self.cohorts.items() if not cohort[index].ready()}

    def assess(self, index, probability):
        existing = self.cache.get(index)
        if existing is not None:
            return existing
        if self.pending(index):
            raise InputError('incomplete')
        values = {}
        for name, sequence in self.cohorts.items():
            counts = sequence[index].counts()
            values[name] = Assessment(counts, probability(counts))
        self.cache[index] = values
        return values
