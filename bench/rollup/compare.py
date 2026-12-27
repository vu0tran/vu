"""Warm file-to-result latency. Run from the Vu checkout with Python 3.10+."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import random
import shlex
import statistics
import subprocess as sp
import tempfile
import time

import duckdb
import polars as pl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REV = "873bb2eb6b821c88965aed7c7a3a97245ef66a28"


def events(rows, keys):
    rng = random.Random(872)
    for _ in range(rows):
        yield f"svc-{rng.randrange(keys)}", f"/records/{rng.randrange(1 << 24)}", rng.randrange(100000)


def files(revision):
    # Top-level project component, full path and blob size over 20 snapshots.
    revs = sp.check_output(["git", "rev-list", "--first-parent", "-20", revision], cwd=ROOT)
    if len(revs.splitlines()) != 20:
        raise RuntimeError("Need at least 20 first-parent commits for the snapshots")
    for rev in revs.decode().splitlines():
        data = sp.check_output(["git", "ls-tree", "-rlz", rev], cwd=ROOT)
        for record in data.rstrip(b"\0").split(b"\0"):
            meta, path = record.split(b"\t", 1)
            if meta.split()[1] == b"blob":
                name = path.decode()
                yield name.split("/")[0], name, int(meta.split()[-1])


def write_input(path, source, spaced):
    totals = Counter()
    sep = (", ", ": ") if spaced else (",", ":")
    with path.open("w") as out:
        out.write("[")
        n = 0
        for service, url, size in source:
            if n:
                out.write(sep[0])
            out.write(json.dumps(dict(service=service, path=url, bytes=size), separators=sep))
            totals[service] += size
            n += 1
        out.write("]")
    return n, totals


def check(answer, totals, grouped):
    expected = totals if grouped else {"all": sum(totals.values())}
    values = sorted(expected.values(), reverse=True)[:20]
    if (len(dict(answer)) != len(answer) or [v for k, v in answer] != values
            or any(expected.get(k) != v for k, v in answer)):
        raise ValueError(f"wrong answer {answer}, expected {Counter(expected).most_common(20)}")


def native(exe, path, grouped, count, totals):
    out = sp.check_output([exe, path, "group" if grouped else "sum", str(count + 1)], text=True)
    lines = iter(out.splitlines())
    for i in range(count + 1):
        elapsed = float(next(lines))
        result = []
        for _ in range(min(20, len(totals)) if grouped else 1):
            value, name = next(lines).split(" ", 1)
            result.append((name, int(value)))
        check(result, totals, grouped)
        if i:
            yield elapsed
    if list(lines):
        raise ValueError("unexpected native output")


def polars(path, grouped):
    schema = {"service": pl.String, "bytes": pl.Int64} if grouped else {"bytes": pl.Int64}
    df = pl.read_json(path, schema=schema)
    if grouped:
        return df.group_by("service").agg(pl.col("bytes").sum()).sort("bytes", descending=True).head(20).rows()
    return [("all", df["bytes"].sum())]


def run(args, tmp):
    binaries = {}
    for name, compiler in [("Vu", ROOT / "vu"), ("baseline", args.baseline)]:
        if compiler:
            binaries[name] = tmp / name
            sp.run([compiler, "build", HERE / "query.vu", "-o", binaries[name]], check=True)
    flags = sp.check_output(["pkg-config", "--cflags", "--libs", "simdjson"], text=True)
    binaries["simdjson"] = tmp / "simd"
    sp.run([os.getenv("CXX", "c++"), "-std=c++17", "-O3", "-DNDEBUG", "-march=native",
            HERE / "query.cpp", "-o", binaries["simdjson"], *shlex.split(flags)], check=True)
    db = duckdb.connect()
    print("Polars", pl.__version__, "threads", pl.thread_pool_size(), "DuckDB", duckdb.__version__,
          "threads", db.sql("select current_setting('threads')").fetchall()[0][0],
          "simdjson", sp.check_output(["pkg-config", "--modversion", "simdjson"], text=True).strip())
    path = tmp / "events.json"
    engines = [*binaries, "Polars", "DuckDB"]
    report = {}
    print("ms (median)".ljust(24), *(x.rjust(10) for x in engines))
    for case in args.cases:
        source = files(args.rev) if case == "repo" else events(args.rows, 75000 if case == "wide" else 700)
        n, totals = write_input(path, source, case == "spaced")
        print(f"{case}  {n} rows  {path.stat().st_size} bytes  {len(totals)} groups", flush=True)
        for query in ["sum", "group"]:
            grouped = query == "group"
            sql = ("SELECT service, sum(bytes) AS total" if grouped else "SELECT 'all', sum(bytes)")
            sql += """ FROM read_json(?, format='array', columns={
                      service:'VARCHAR',path:'VARCHAR',bytes:'BIGINT'})"""
            if grouped:
                sql += " GROUP BY service ORDER BY total DESC LIMIT 20"
            samples = defaultdict(list)
            for i in range(args.rounds):
                offset = i % len(engines)
                for name in engines[offset:] + engines[:offset]:
                    if name in binaries:
                        times = native(binaries[name], path, grouped, args.runs, totals)
                        samples[name].extend(t * 1000 for t in times)
                        continue
                    for j in range(args.runs + 1):
                        start = time.perf_counter()
                        result = (polars(path, grouped) if name == "Polars"
                                  else db.execute(sql, [str(path)]).fetchall())
                        elapsed = time.perf_counter() - start
                        check(result, totals, grouped)
                        if j:
                            samples[name].append(1000 * elapsed)
            report[case + "/" + query] = dict(samples)
            print(f"{case}/{query}".ljust(24), *(f"{statistics.median(samples[k]):10.2f}" for k in engines), flush=True)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path)
    p.add_argument("--rows", type=int, default=300000)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--rev", default=REV)
    p.add_argument("--output", type=Path)
    cases = ("compact", "spaced", "wide", "repo")
    p.add_argument("--cases", choices=cases, nargs="+", default=cases)
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as work:
        run(args, Path(work))
