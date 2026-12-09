# Paired Lookout

Run shadow model canaries with tagged paired assessments. A study contains a fixed set of traffic slices and scheduled assessment cohorts. The same terminal process receives labels, selects which evaluator serves each request, and can produce a reconciled edge trace.

```sh
python3.11 -B -m lookout session --input examples/ordinary.ndjson
python3.11 -B -m unittest discover -s tests
python3.11 -B -m lookout session --input examples/ordinary.ndjson > ordinary.receipts
python3.11 -B -m lookout audit --input ordinary.receipts
```

`session` also accepts NDJSON on stdin and flushes a receipt for every complete line. `audit` reads a completed session's output and checks the request totals against the reported close state. The [wire contract](docs/PROTOCOL.md) covers commands and guards. [Capacity replay](docs/REPLAY.md) describes the deterministic round-robin streams. No service or network is required.
