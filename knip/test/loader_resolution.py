"""Exercise Knip-relative loader resolution and single-level ignores without npm."""
import os
from pathlib import Path
import subprocess
import tempfile


def put(file, text):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)


def run(root, version):
    env = dict(os.environ, VKNIP_COMPAT=version)
    return subprocess.run([os.environ['VKNIP'], '--no-progress', '--include', 'unresolved'],
                          cwd=root, env=env, capture_output=True, text=True, timeout=30)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / 'project'
    put(root / 'package.json', '{"name":"fixture","main":"src/main.ts"}')
    put(root / 'src/main.ts', "import './generated/direct'\nimport './generated/deeper/missing'\n")
    put(root / '.gitignore', 'src/generated/*\n')
    # A module in a parent directory must not shadow Knip's own loader.
    put(root.parent / 'node_modules/jiti/index.js',
        "module.exports = () => () => { throw new Error('wrong loader') }\n")
    put(root / 'node_modules/knip/package.json', '{"name":"knip","main":"index.js"}')
    put(root / 'node_modules/knip/index.js', '')
    put(root / 'node_modules/knip/node_modules/jiti/index.js',
        "module.exports = () => () => ({ entry: ['src/main.ts'] })\n")
    put(root / 'knip.config.ts', "throw new Error('requires fixture loader')\n")
    result = run(root, '6.16')
    assert result.returncode == 1 and 'Error loading' not in result.stderr, result
    assert 'generated/deeper/missing' in result.stdout and 'generated/direct' not in result.stdout, result
    # The 6.44 profile still ignores the entire subtree.
    result = run(root, '6.44')
    assert result.returncode == 0 and 'Error loading' not in result.stderr, result
    put(root / '.gitignore', 'src/generated/\n')
    result = run(root, '6.16')
    assert result.returncode == 0 and 'Error loading' not in result.stderr, result
print('vknip loader and ignore checks passed')
