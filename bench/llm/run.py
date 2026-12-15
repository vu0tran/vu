"""Build and test a Vu/Rust pair: python3 run.py DIR_VU DIR_RS [--output FILE]

For each task and language: does it compile, exit successfully, and produce exactly the reference
output for every input (10 s limit each)? Writes a new results file and prints a token report."""
import argparse, json, os, random, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report, tasks

HERE = os.path.dirname(os.path.abspath(__file__))
VU = os.environ.get('VU', os.path.join(HERE, '..', '..', 'vu'))
TOK = os.path.join(HERE, '..', '..', 'tools', 'count_tokens.py')


def output_matches(process, wanted):
    return process.returncode == 0 and process.stdout == wanted


def count_tokens(path):
    result = subprocess.run(
        [sys.executable, TOK, '--require-formatters', path], capture_output=True, text=True)
    match = re.search(r'(\d+) tokens', result.stdout)
    if result.returncode or not match:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f'could not count tokens for {path}: {detail}')
    return int(match.group(1))


def version(command):
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        return 'unavailable'
    return (result.stdout or result.stderr).strip().split('\n')[0]


def run(dirs):
    results = {'_meta': {
        'schema': 2,
        'requires_zero_exit': True,
        'random_seed': 1,
        'timeout_seconds': 10,
        'tokenizer': 'o200k_base (gpt-tokenizer, tools/package-lock.json)',
        'normalization': 'comments removed; rustfmt for Rust; Vu unchanged',
        'vu_version': version([VU, '--version']),
        'rustc_version': version(['rustc', '--version']),
        'rustfmt_version': version(['rustfmt', '--version']),
    }}
    with tempfile.TemporaryDirectory() as work:
        for task in tasks.TASKS:
            inputs = task.gen(random.Random(1))
            wanted = [task.ref(value) for value in inputs]
            for lang in ('vu', 'rs'):
                src = os.path.join(dirs[lang], task.name + '.' + lang)
                exe = os.path.join(work, lang + '_' + task.name)
                result = {'exists': os.path.exists(src)}
                if result['exists']:
                    if lang == 'vu':
                        compile_result = subprocess.run(
                            [VU, 'build', src, '-o', exe], capture_output=True, text=True)
                    else:
                        compile_result = subprocess.run(
                            ['rustc', '-O', '--edition', '2021', src, '-o', exe],
                            capture_output=True, text=True)
                    result['compiles'] = compile_result.returncode == 0
                    result['error'] = '' if result['compiles'] else '\n'.join(
                        line for line in (compile_result.stderr + compile_result.stdout).split('\n')
                        if line.strip())[:600]
                    passed_count, nonzero, failures = 0, 0, []
                    if result['compiles']:
                        for index, (input_text, wanted_text) in enumerate(zip(inputs, wanted)):
                            try:
                                process = subprocess.run(
                                    [exe], input=input_text, capture_output=True, text=True,
                                    timeout=10, errors='replace')
                                if output_matches(process, wanted_text):
                                    passed_count += 1
                                else:
                                    nonzero += process.returncode != 0
                                    failures.append((index, process.returncode, process.stdout[:120],
                                                     wanted_text[:120], process.stderr[-200:]))
                            except subprocess.TimeoutExpired:
                                failures.append((index, 'timeout', '', '', ''))
                    result['passed'] = passed_count
                    result['total'] = len(inputs)
                    result['nonzero'] = nonzero
                    result['fails'] = failures[:2]
                    result['tokens'] = count_tokens(src)
                results[f'{task.name}/{lang}'] = result
    return results


def print_tasks(results):
    print(f"{'task':10} {'Vu':>22} {'Rust':>22}")
    totals = {'vu': [0, 0], 'rs': [0, 0]}
    for task in tasks.TASKS:
        cells = []
        for lang in ('vu', 'rs'):
            result = results[f'{task.name}/{lang}']
            if not result['exists']:
                cells.append('missing')
                continue
            totals[lang][0] += result['compiles']
            totals[lang][1] += report.passed(result)
            if not result['compiles']:
                cells.append(f"no compile, {result['tokens']} tok")
            else:
                cells.append(f"{result['passed']}/{result['total']} pass, {result['tokens']} tok")
        print(f'{task.name:10} {cells[0]:>22} {cells[1]:>22}')
    for lang in ('vu', 'rs'):
        print(f'{lang}: compiles {totals[lang][0]}/{len(tasks.TASKS)}, '
              f'all tests pass {totals[lang][1]}/{len(tasks.TASKS)}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('vu_dir')
    parser.add_argument('rust_dir')
    parser.add_argument('--output', help='new results path (must not already exist)')
    args = parser.parse_args(argv)
    dirs = {'vu': args.vu_dir, 'rs': args.rust_dir}
    path = args.output or os.path.join(HERE, 'results_' + os.path.basename(args.vu_dir.rstrip('/')) + '.json')
    if os.path.exists(path):
        parser.error(f'refusing to overwrite {path}; pass a new --output path')
    results = run(dirs)
    with open(path, 'x', encoding='utf-8') as file:
        json.dump(results, file, indent=1)
        file.write('\n')
    print_tasks(results)
    print()
    report.report(path)


if __name__ == '__main__':
    main()
