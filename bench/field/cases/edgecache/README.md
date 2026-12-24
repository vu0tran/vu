# Edge cache replay

Capacity and key space precede tick-ordered triples of key, payload size and TTL. A zero size reads the entry. Expire stale entries on access. Refresh hits and writes to most recent, evict the least recent key at capacity. Report hits, misses, evictions and served bytes.
