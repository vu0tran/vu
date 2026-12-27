# Making real programs faster: notes to work from

`apps.py` builds real programs (HTTP servers, a Redis server, jq, shellcheck, grep) with two compilers and puts
them under the same load. An optimization counts as reaching production programs when a line here moves.

## Setting up (macOS or Linux; from the folder that holds this clone)

```sh
git worktree add --detach ../vu-before 639bb43a      # the compiler before #252, the baseline of the table below
(cd ../vu-before && ./vu version) && ./vu version    # each builds itself from its seed the first time
APPS="jq*" python3 bench/apps/apps.py /tmp/apps 3 before=../vu-before new=.
```

The servers need `wrk`, and the Redis server `redis-benchmark` (`brew install wrk redis`, or `apt-get install wrk
redis-tools`); without them those lines are left out. Run 3 rounds of the affected programs while working, 9 of
all of them before a claim. macOS can't pin a program to a core, so its spread is wider: run one compiler under two names first.

## Where it stands (Graviton4, 9 rounds, processor time against the compiler before #252)

| program | with #258 | and with the fixes of this branch |
|---|---|---|
| jq, three filters | 0.879 to 0.889 | 0.888 to 0.906 |
| grep (its own error is 4%) | 0.936 | 0.918 |
| JSON server, HTTP by hand | 1.004 | 0.999 |
| JSON server, std/http | 0.995 | 0.990 |
| JSON server that makes a tree | **1.039** | 1.009 |
| hello, three servers | 1.001 to 1.016 | 1.002 to 1.030 |
| Redis, shellcheck | 0.994, 1.004 | 0.986, 0.999 |

So the optimizations so far reach jq, and not the servers.

## What to do next

1. **JSON decoding.** In the std/http JSON server about 44% of the cycles are the kernel's; of the samples, `vu_jdec_*`
   (from_json into structs) had 17%, `vu_jskip` 6%, `vu_jchk_Str` 6%, `vu_jobj_key` 5%.
2. **The tree server** (`bench/http/json.vu`): `skip_ws` and `text` had 38% of its samples. Both already read 16
   bytes at a time; most of their runs are short.
3. **A server with a database:** `examples/saas` under load against a real PostgreSQL. Not measured yet.
4. **Known slow spellings:** `let n = x.name + ""` where no copy is needed; counting into an Int map (3.5 times a
   plain list); sort then dedup (about 4 times); building a string backwards (about 37 times).

Profile first, change one thing, then measure it here and with `bench/automatic/survey.py`.
