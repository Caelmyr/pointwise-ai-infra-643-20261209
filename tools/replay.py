"""Build deterministic synthetic shift and short operator replays."""
import argparse
import json
from random import Random


PRODUCTION = {'bias': 1, 'coefficients': [3, -1, 2, -4]}
SHADOW = {'bias': -1, 'coefficients': [-3, 1, 4, 2]}


def command(window, operation, **fields):
    return {'op': operation, 'id': window, **fields}


def initial(window, sizes, alpha='1/20'):
    return command(window, 'open', slices=sizes, alpha=alpha, production=PRODUCTION, shadow=SHADOW)


def request(window, name, serial, features=None):
    return command(window, 'route', slice=name, token=f'r{serial}', features=[1, 2, -1, 0] if features is None else features)


def pieces(window, name, phase, labels, stride, reverse):
    offsets = range(0, len(labels), stride)
    if reverse:
        offsets = reversed(offsets)
    for offset in offsets:
        yield command(window, 'fragment', slice=name, phase=phase, offset=offset, pairs=labels[offset:offset + stride])


def labels(size, cell, stage, rng):
    direction = (2, 5, 9, 14, 2, 8, 15, 7)[(cell + stage) % 8]
    symbols = []
    for _ in range(size):
        draw = rng.randrange(20)
        symbols.append('+' if draw < direction else '-' if draw < 17 else '=')
    return ''.join(symbols)


def ordinary_profile(early, window, cell):
    if early:
        return [4 + (window + cell) % 5, 128 + 32 * ((cell + window) % 5)]
    return [128 + 32 * ((cell + window) % 5), 256 + 32 * (cell % 4)]


def shift(early, count):
    for shift_index in range(count):
        window = f'window-{shift_index % 32}'
        rng = Random(2819 + shift_index)
        sizes = {f'zone-{cell}': ordinary_profile(early, shift_index, cell) for cell in range(8)}
        yield initial(window, sizes)
        serial = 0
        first = None
        for name in reversed(sizes):
            row = request(window, name, serial)
            first = row if first is None else first
            serial += 1
            yield row
        for phase in range(2):
            yield command(window, 'look', phase=phase)
            for cell, (name, lengths) in enumerate(sizes.items()):
                sequence = labels(lengths[phase], cell, phase, rng)
                stride = 17 + ((shift_index + 7 * cell) % 69)
                for fragment in pieces(window, name, phase, sequence, stride, (phase + cell + shift_index) % 2 != 0):
                    yield fragment
            yield command(window, 'look', phase=phase)
            for name in sizes:
                for _ in range(3):
                    features = [rng.randint(-32768, 32767) for _ in range(4)]
                    yield request(window, name, serial, features)
                    serial += 1
        yield first
        yield command(window, 'look', phase=0)
        yield command(window, 'status')
        yield command(window, 'close')
        yield command(window, 'close')


def short(name, alpha, observations):
    yield initial(name, {cell: [len(data)] for cell, data in observations.items()}, alpha)
    for index, cell in enumerate(observations):
        yield request(name, cell, index)
        yield from pieces(name, cell, 0, observations[cell], 3, True)
    yield command(name, 'look', phase=0)
    for index, cell in enumerate(observations):
        yield request(name, cell, index + len(observations))
    yield command(name, 'close')


def public_example(name):
    if name == 'ordinary':
        return short(name, '1/20', {'east': '++++++++'})
    if name == 'pair-direction':
        return short(name, '1/20', {'east': '+++++---'})
    if name == 'guarded':
        return short(name, '1/20', {'east': '+++++', 'west': '-----', 'spare': '===='})
    return short(name, '1/16', {'east': '+++++', 'west': '+++++'})


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('case', choices=['daily', 'early', 'ordinary', 'pair-direction', 'guarded', 'equal'])
    cli.add_argument('--count', type=int, default=256)
    args = cli.parse_args()
    events = shift(args.case == 'early', args.count) if args.case in {'daily', 'early'} else public_example(args.case)
    for row in events:
        print(json.dumps(row, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
