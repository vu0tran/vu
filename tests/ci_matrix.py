"""Build the regular Actions matrix, keeping each suite on its original platforms."""
import json
import os

LINUX = 'ubuntu-24.04'
ARM = 'ubuntu-24.04-arm'
MAC = 'macos-15'
FULL = ('core', 'services', 'mcp', 'fetch', 'split', 'targeted1', 'targeted2',
        'targeted3', 'targeted4', 'split2', 'split3')
# GitHub can queue macOS jobs long after a previous job finishes. On main,
# run the same ten groups in pairs. Each pair shares provisioning and a
# seed build. Keep PR groups and check names unchanged.
MAC_PAIRS = (('core', 'mcp'), ('targeted1', 'split'), ('targeted2', 'split2'),
             ('targeted3', 'split3'), ('targeted4', 'services'))


def job(image, *groups):
    return dict(os=image, group=groups[0], name=' + '.join(groups),
                services='services' in groups, mcp='mcp' in groups,
                split=next((s for s in groups if s.startswith('split')), ''))


def matrix(event, selection, draft):
    groups = FULL if selection == 'all' else [x for x in json.loads(selection) if x in FULL]
    if draft:
        return [job(LINUX, 'core')] if 'core' in groups else []
    jobs = [job(LINUX, g) for g in groups]
    portable = [g for g in groups if g not in ('split', 'split2', 'split3', 'services')]
    jobs.extend(job(ARM, g) for g in portable)
    if event == 'push' and selection == 'all':
        jobs.extend(job(MAC, *pair) for pair in MAC_PAIRS)
    else:
        mac = portable if event == 'pull_request' else groups
        jobs.extend(job(MAC, g) for g in mac if g != 'fetch')
    return jobs


if __name__ == '__main__':
    jobs = matrix(os.environ['EVENT'], os.environ['G'], os.environ['DRAFT'] == 'true')
    print('m=' + json.dumps({'include': jobs or [job(LINUX, 'core')]}, separators=(',', ':')))
    print('any=' + ('true' if jobs else 'false'))
