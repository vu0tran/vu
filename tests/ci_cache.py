"""Bound the optional test binary archives for Actions. Never prune a shared cache."""
import os
from pathlib import Path
import re
import subprocess
import sys

# Leave room for the compiler, reporting lag, and concurrent saves. A push
# has 16 gate parts and at most 28 regular jobs. Count uncompressed bytes.
JOBS = 44
TARGET = 8_000_000_000
MIB = 1024 * 1024


def allowance(used):
    if used < 0:
        return 0
    per_job = min(128 * MIB, (TARGET - used) // JOBS)
    return per_job if per_job >= 16 * MIB else 0


def budget():
    try:
        usage = subprocess.check_output([
            'gh', 'api', f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/cache/usage',
            '--jq', '.active_caches_size_in_bytes'], text=True, timeout=15)
        return allowance(int(usage))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        print('Cache usage unavailable. Skipping new test archives.', file=sys.stderr)
        return 0


def cache_entry(path):
    if path.is_symlink() or not path.is_file():
        return False
    # Zero means a clean GCC audit of these exact inputs. All other
    # results are rebuilt, including counts from the old audit format.
    if re.fullmatch('audit6-[a-f0-9]{64}', path.name):
        return path.stat().st_size == 2 and path.read_bytes() == b'0\n'
    if path.name == 'system':
        return True
    return bool(re.fullmatch('[a-f0-9]{64}', path.name)) and os.access(path, os.X_OK)


def start(temp):
    # The archive never contains the local prebuild script or other
    # scratch files. Move its contents into a new, private build store.
    archive = temp / 'vu-binaries'
    store = temp / 'vu-builds'
    store.mkdir()
    if archive.is_dir() and not archive.is_symlink():
        for f in archive.iterdir():
            if cache_entry(f):
                f.rename(store / f.name)
    print(f'Restored {len(list(store.iterdir()))} build cache entries')
    with open(os.environ['GITHUB_ENV'], 'a') as out:
        print(f'VU_CACHE={store}', file=out)


def stage(temp, limit):
    archive = temp / 'vu-binaries'
    store = temp / 'vu-builds'
    if not limit or store.is_symlink() or archive.is_symlink():
        return 0
    archive.mkdir(exist_ok=True)
    if any(archive.iterdir()):
        return 0
    # Keep the system stamp and small audit results first. Vu touches hits, so recent
    # binaries take precedence over older entries from the restored archive.
    files = sorted((p for p in store.iterdir() if cache_entry(p)),
                   key=lambda p: (p.name == 'system', p.name.startswith('audit6-'), p.stat().st_mtime_ns),
                   reverse=True)
    total = 0
    for f in files:
        size = f.stat().st_size + 2048  # allow room for the archive header
        if total + size <= limit:
            os.link(f, archive / f.name)
            total += size
    print(f'Staged {total} bytes of {limit} allowed')
    return total if any(p.name != 'system' for p in archive.iterdir()) else 0


def main():
    action = sys.argv[1]
    if action == 'budget':
        print(f'bytes={budget()}')
    elif action == 'start':
        start(Path(os.environ['RUNNER_TEMP']))
    elif action == 'stage':
        size = stage(Path(os.environ['RUNNER_TEMP']), int(os.environ['JOB_BYTES']))
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            print('save=' + ('true' if size else 'false'), file=out)
    else:
        raise SystemExit('expected budget, start or stage')


if __name__ == '__main__':
    main()
