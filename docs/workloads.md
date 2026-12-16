# Independent I/O and incremental processing

These interfaces make the assumptions needed for optimization explicit.
Recompiling existing sequential code leaves its effects and error order unchanged.

## Concurrent HTTP requests

```vu
let results = http.fetch_parallel(net, [http.req("GET", a), http.req("GET", b)], 8, true)?
for r in results:
  if r.ok: print(r.resp.body)
  else: print(r.error)
```

Pass independent requests. Every request runs even if another fails. The last
argument enables public-address restrictions for untrusted URLs. The pool takes
ownership of the list, assigns work to at most the requested number of tasks
and returns results in input order. Each worker keeps its own connections for
this call. Use fetch_all on a persistent client for HTTP/2 multiplexing.

## Batched PostgreSQL lookups

```vu
let rows = pg.query_many(net, &db, "select * from orders where user_id = $1", [["42"], ["17"]])?
```

Use in a function that propagates pg.Error or handles it with match. Each
parameter list produces a separate Rows in order, including duplicate keys.
The driver pipelines up to 64 executions of one statement per Sync and stops
adding work after reaching 256 KiB of request data. A single parameter list
can exceed this threshold. Results accumulate in memory. An empty batch
sends nothing.

Use independent reads. Each window shares one implicit transaction outside
an explicit transaction. An error skips remaining executions in that window,
drains to ReadyForQuery and fails the call. Earlier windows may already have
committed. Inside an explicit transaction a server error may require rollback.
No automatic retries. Use copy_in or copy_out for COPY.

## File processing

```vu
fn count(var counts: {Str: Int}, row: [Str]) -> Bool:
  counts[row[0]] = counts.get(row[0], 0) + 1
  return true

var counts: {Str: Int} = {}
lines.csv(fs, "orders.csv", &counts, count)?
```

The first record is delivered too. CSV supports doubled quotes, quoted newlines,
LF and CRLF. For logs use lines.fold with a Str callback argument. Returning
false closes the file early. Memory grows with the longest record and the
state you retain. Reads are synchronous and intended for regular files.

To compare peak RSS on Linux, use the same input for both runs.

```sh
./vu build --release bench/workloads/log_size.vu -o /tmp/log_size
/usr/bin/time -v /tmp/log_size 0 input.log
/usr/bin/time -v /tmp/log_size 1 input.log
```

## Incremental totals

```vu
var orders = data.Totals()
data.put_total(&orders, "A", 500)
data.put_total(&orders, "A", 350)
print("{orders.total}")
data.remove_total(&orders, "A")
```

Only update through these functions. One checked Int contribution per
string key, expected constant time for changes, constant time for reads.

## Task-local metrics

```vu
let sink = metrics.start()
var counter = metrics.Counter(sink.share())
metrics.increment(&counter, "GET /")
metrics.flush(&counter)
let counts = metrics.snapshot(sink)?
sink.close()
```

Share one sink and give each worker its own counter. A worker sends one
map every 1024 increments. Use metrics.scoped to flush the final partial
batch on return or error, or call flush before signalling completion.
Snapshots include batches already published to the sink. Join workers,
take the final snapshot and close the sink in that order. Use a bounded
set of labels since the collector retains a value for each distinct key.
