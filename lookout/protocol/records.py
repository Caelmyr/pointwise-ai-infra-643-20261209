"""Decode one bounded command without accepting ambiguous object fields."""
import json

from .models import (
    Fragment, InputError, LinearModel, MAX_COORDINATE, MAX_FEATURES, MAX_PAIRS,
    MAX_PHASES, MAX_SLICES, PathRequest, SlicePlan, Study, exact_level, key,
    number, vector,
)

MAX_LINE = 65536
OPERATIONS = {
    'open': {'op', 'id', 'alpha', 'slices', 'production', 'shadow'},
    'fragment': {'op', 'id', 'slice', 'phase', 'offset', 'pairs'},
    'look': {'op', 'id', 'phase'},
    'route': {'op', 'id', 'slice', 'token', 'features'},
    'status': {'op', 'id'},
    'close': {'op', 'id'},
}


def object_fields(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise InputError('duplicate-field')
        result[name] = value
    return result


def reject_constant(_):
    raise InputError('constant')


def record(raw):
    try:
        obj = json.loads(raw.decode('utf-8', errors='strict'), object_pairs_hook=object_fields, parse_constant=reject_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise InputError('record') from error
    except ValueError as error:
        if isinstance(error, InputError):
            raise
        raise InputError('record') from error
    if not isinstance(obj, dict) or not isinstance(obj.get('op'), str):
        raise InputError('operation')
    expected = OPERATIONS.get(obj['op'])
    if expected is None or set(obj) != expected:
        raise InputError('fields')
    key(obj['id'], 'id')
    return obj


def model(spec, width):
    if not isinstance(spec, dict) or set(spec) != {'bias', 'coefficients'}:
        raise InputError('model')
    bias = number(spec['bias'], -2**31, 2**31-1, 'bias')
    return LinearModel(bias, vector(spec['coefficients'], width, 'coefficients'))


def study(row):
    items = row['slices']
    if not isinstance(items, dict) or not 1 <= len(items) <= MAX_SLICES:
        raise InputError('slices')
    slices = []
    phase_count = None
    for name, stages in sorted(items.items()):
        key(name, 'slice')
        if not isinstance(stages, list) or not 1 <= len(stages) <= MAX_PHASES:
            raise InputError('stages')
        if phase_count is not None and phase_count != len(stages):
            raise InputError('stages')
        phase_count = len(stages)
        sizes = tuple(number(size, 1, MAX_PAIRS, 'pairs-size') for size in stages)
        slices.append(SlicePlan(name, sizes))
    production = row['production']
    if not isinstance(production, dict) or not isinstance(production.get('coefficients'), list):
        raise InputError('model')
    width = number(len(production['coefficients']), 1, MAX_FEATURES, 'coefficients')
    return Study(row['id'], exact_level(row['alpha']), tuple(slices), model(production, width), model(row['shadow'], width))


def fragment(row):
    values = row['pairs']
    if not isinstance(values, str) or not 1 <= len(values) <= MAX_PAIRS or set(values) - {'+', '-', '='}:
        raise InputError('pairs')
    return Fragment(key(row['slice'], 'slice'), number(row['phase'], 0, MAX_PHASES - 1, 'phase'), number(row['offset'], 0, MAX_PAIRS - 1, 'offset'), values)


def phase(row):
    return number(row['phase'], 0, MAX_PHASES - 1, 'phase')


def path_request(row, width):
    return PathRequest(key(row['slice'], 'slice'), key(row['token'], 'token'), vector(row['features'], width, 'features'))
