# Capacity replay

Both generated workloads contain 256 independent studies, eight slices, two scheduled stages, and work through the same `session` command as the examples. The `daily` schedule exercises standard 128/256 pair cohorts, variable partitioning, healthy, tied and degraded outcomes, and routing around each stage. The `early` schedule exercises sparse initial labels and later confirmation cohorts. Odd windows reverse fragment fill order. The generator runs once outside the measured interval and emits compact UTF-8 NDJSON.

```sh
python3.11 -B -m tools.replay daily > daily.ndjson
python3.11 -B -m tools.replay early > early.ndjson
/usr/bin/time -f 'wall_s=%e rss_kib=%M exit=%x' taskset -c "$CORE" python3.11 -B -m lookout session --input daily.ndjson > daily.receipts
python3.11 -B -m lookout audit --input daily.receipts
```

The resource envelope covers process start, real parsing, evaluation, state transitions, writing all receipts and exit in a fresh process on one logical Linux CPU. The input generator and subsequent receipt audit run separately.
