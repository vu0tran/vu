#!/usr/bin/env python3
"""Report paired source-token counts without hiding incorrect programs."""
import argparse
import json
import os
import sys


LANGUAGES = ('vu', 'rs')


def passed(result):
    """True only when the recorded program compiled and passed a nonempty test set."""
    return (result.get('exists', False) and result.get('compiles', False) and
            result.get('total', 0) > 0 and result.get('passed') == result.get('total'))


def tasks_in(results):
    return sorted({key.rsplit('/', 1)[0] for key in results if key.endswith(('/vu', '/rs'))})


def token_count(result):
    value = result.get('tokens')
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def summarize(results):
    pairs = []
    failures = []
    for task in tasks_in(results):
        entries = {lang: results.get(f'{task}/{lang}', {}) for lang in LANGUAGES}
        for lang, result in entries.items():
            if not passed(result):
                failures.append((task, lang, result))
        tokens = {lang: token_count(entries[lang]) for lang in LANGUAGES}
        if all(tokens[lang] is not None for lang in LANGUAGES):
            pairs.append((task, tokens, all(passed(entries[lang]) for lang in LANGUAGES)))
    return pairs, failures


def totals(pairs):
    answer = {lang: sum(pair[1][lang] for pair in pairs) for lang in LANGUAGES}
    answer['vu_wins'] = sum(pair[1]['vu'] < pair[1]['rs'] for pair in pairs)
    answer['rust_wins'] = sum(pair[1]['rs'] < pair[1]['vu'] for pair in pairs)
    answer['ties'] = sum(pair[1]['rs'] == pair[1]['vu'] for pair in pairs)
    return answer


def difference(vu, rust):
    delta = vu - rust
    percent = None if rust == 0 else delta * 100.0 / rust
    return delta, percent


def failure_reason(result):
    if not result.get('exists', False):
        return 'source missing'
    if not result.get('compiles', False):
        error = ' '.join(result.get('error', '').split())
        return 'does not compile' + (f': {error}' if error else '')
    total = result.get('total', 0)
    count = result.get('passed', 0)
    reasons = []
    nonzero = result.get('nonzero', 0)
    if nonzero:
        reasons.append(f'{nonzero} nonzero exit' + ('s' if nonzero != 1 else ''))
    if not total:
        reasons.append('no tests recorded')
    elif count != total:
        reasons.append(f'{count}/{total} tests passed')
    return ', '.join(reasons) or 'not recorded as passing'


def format_scope(name, pairs):
    total = totals(pairs)
    delta, percent = difference(total['vu'], total['rs'])
    delta_text = f'{delta:+,}'
    if percent is not None:
        delta_text += f' ({percent:+.1f}%)'
    wins = f"{total['vu_wins']}/{total['ties']}/{total['rust_wins']}"
    return (f'{name:<18} {len(pairs):>5} {total["vu"]:>9,} {total["rs"]:>9,} '
            f'{delta_text:>18} {wins:>15}')


def report(path, stream=sys.stdout):
    with open(path, encoding='utf-8') as file:
        results = json.load(file)
    return report_results(os.path.basename(path), results, stream)


def report_results(label, results, stream=sys.stdout):
    pairs, failures = summarize(results)
    passing_pairs = [pair for pair in pairs if pair[2]]
    meta = results.get('_meta', {})

    print(label, file=stream)
    print('scope              pairs        Vu      Rust       Vu - Rust  wins/ties/losses', file=stream)
    print(format_scope('all token pairs', pairs), file=stream)
    print(format_scope('both pass', passing_pairs), file=stream)
    print('  wins/ties/losses are per task for Vu versus Rust.', file=stream)
    if meta.get('requires_zero_exit'):
        print('  pass = compiled, exited 0, and matched every reference output.', file=stream)
    else:
        print('  archived run: exit status was not recorded; pass means the stored harness result.', file=stream)
    print('failures:', file=stream)
    if failures:
        for task, lang, result in failures:
            print(f'  {task}/{lang}: {failure_reason(result)}', file=stream)
    else:
        print('  none', file=stream)
    missing_tokens = len(tasks_in(results)) - len(pairs)
    if missing_tokens:
        print(f'missing token pairs: {missing_tokens}', file=stream)
    return not failures and missing_tokens == 0


def combine(named_results):
    """Combine runs without conflating tasks that have the same name."""
    combined = {'_meta': {
        'requires_zero_exit': all(results.get('_meta', {}).get('requires_zero_exit', False)
                                  for _, results in named_results)
    }}
    for index, (name, results) in enumerate(named_results):
        prefix = f'{index + 1}:{name}'
        for key, value in results.items():
            if key.endswith(('/vu', '/rs')):
                combined[f'{prefix}:{key}'] = value
    return combined


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', nargs='+', help='results JSON written by run.py')
    args = parser.parse_args(argv)
    loaded = []
    for index, path in enumerate(args.results):
        if index:
            print()
        with open(path, encoding='utf-8') as file:
            results = json.load(file)
        name = os.path.basename(path)
        loaded.append((name, results))
        report_results(name, results)
    if len(loaded) > 1:
        print()
        report_results(f'combined ({len(loaded)} runs)', combine(loaded))


if __name__ == '__main__':
    main()
