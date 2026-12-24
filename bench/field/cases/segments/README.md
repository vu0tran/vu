# Sorted storage compaction

Merge a journal of key/value writes into a sorted base table. The first number is the flush threshold. For each full or final partial batch, deduplicate by last write, merge with the previous run and discard tombstones (-1). Emit live key count and sum of values after each flush and the final ordered contents.
