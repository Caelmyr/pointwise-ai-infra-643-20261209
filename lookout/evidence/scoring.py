"""Local paired evidence values."""
from fractions import Fraction
from functools import lru_cache


@lru_cache(maxsize=256)
def negative_tail(discordant, worse):
    """Translate an adverse count into the deployed local evidence score."""
    if not 0 <= worse <= discordant:
        raise ValueError('counts')
    return Fraction(1, 1 << worse)


def probability(counts):
    return negative_tail(counts.discordant, counts.worse)


def profile(counts):
    """Common diagnostic metrics derived from both outcomes."""
    denominator = max(1, counts.total)
    return {
        'relative_delta': str(Fraction(counts.worse - counts.better, denominator)),
        'parallel_agreement': str(Fraction(counts.tied, denominator)),
    }


def all_adverse(size):
    if size <= 0:
        raise ValueError('size')
    return Fraction(1, 1 << size)

