"""Incremental NDJSON with rejection recovery and receipts before EOF."""
import json

from lookout.protocol import InputError, MAX_LINE, parse_record
from .service import Session


def lines(source, limit=MAX_LINE):
    while raw := source.readline(limit + 1):
        if len(raw) <= limit:
            yield raw
            continue
        while raw and not raw.endswith(b'\n'):
            raw = source.readline(limit + 1)
        yield None


def run(source, sink):
    session = Session()
    for raw in lines(source):
        try:
            if raw is None:
                raise InputError('line-size')
            result = session.accept(parse_record(raw))
        except InputError as error:
            result = {'status': 'error', 'reason': str(error)}
        sink.write(json.dumps(result, separators=(',', ':'), sort_keys=True) + '\n')
        sink.flush()
