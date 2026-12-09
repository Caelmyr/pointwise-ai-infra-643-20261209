"""Exact paired evidence values and diagnostic profiles."""
from fractions import Fraction
from functools import lru_cache
from math import comb


@lru_cache(maxsize=256)
def negative_tail(discordant, worse):
    """Exact one-sided conditional tail.

    Given ``discordant`` labelled directions (the ``+``/``-`` pairs, with
    agreements carrying no directional evidence) and ``worse`` adverse
    directions (only the shadow model failed), the healthy null makes the
    directions independent fair signs conditional on the discordance
    positions.  The returned value is
    ``P(Binomial(discordant, 1/2) >= worse)`` as an exact rational.
    """
    if not 0 <= worse <= discordant:
        raise ValueError('counts')
    if worse == 0:
        return Fraction(1, 1)
    denominator = 1 << discordant
    if worse == discordant:
        return Fraction(1, denominator)
    # Sum C(discordant, k) for k = worse..discordant via the coefficient
    # recurrence C(n, k+1) = C(n, k) * (n-k) / (k+1).
    coefficient = comb(discordant, worse)
    tail_numerator = coefficient
    for k in range(worse, discordant):
        coefficient = coefficient * (discordant - k) // (k + 1)
        tail_numerator += coefficient
    return Fraction(tail_numerator, denominator)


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

