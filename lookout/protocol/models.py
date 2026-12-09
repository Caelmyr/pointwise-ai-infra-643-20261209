"""Wire-independent inputs and bounded model scoring."""
from dataclasses import dataclass
from fractions import Fraction
import re

MAX_SLICES = 16
MAX_PHASES = 8
MAX_PAIRS = 2048
MAX_FEATURES = 32
MAX_COORDINATE = 32767
KEY = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,63}\Z')


class InputError(ValueError):
    """A single rejected command which must not affect session state."""


def key(value, label):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        raise InputError(label)
    return value


def number(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise InputError(label)
    return value


def vector(items, size, label):
    if not isinstance(items, list) or len(items) != size:
        raise InputError(label)
    return tuple(number(item, -MAX_COORDINATE - 1, MAX_COORDINATE, label) for item in items)


def exact_level(value):
    if not isinstance(value, str) or re.fullmatch(r'[1-9][0-9]{0,8}/[1-9][0-9]{0,8}', value) is None:
        raise InputError('alpha')
    result = Fraction(value)
    if not 0 < result < 1:
        raise InputError('alpha')
    return result


@dataclass(frozen=True, slots=True)
class LinearModel:
    bias: int
    coefficients: tuple[int, ...]

    def evaluate(self, features):
        score = self.bias + sum(coefficient * value for coefficient, value in zip(self.coefficients, features, strict=True))
        return score, int(score >= 0)


@dataclass(frozen=True, slots=True)
class SlicePlan:
    name: str
    stages: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Study:
    name: str
    alpha: Fraction
    slices: tuple[SlicePlan, ...]
    production: LinearModel
    shadow: LinearModel

    @property
    def width(self):
        return len(self.production.coefficients)


@dataclass(frozen=True, slots=True)
class Fragment:
    name: str
    phase: int
    offset: int
    pairs: str

    @property
    def end(self):
        return self.offset + len(self.pairs)


@dataclass(frozen=True, slots=True)
class PathRequest:
    name: str
    token: str
    features: tuple[int, ...]
