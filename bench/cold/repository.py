"""Generate a fresh, deterministic TypeScript import chain for vknip."""
from pathlib import Path
import sys


def main():
    root = Path(sys.argv[1])
    root.mkdir()
    src = root / 'src'
    src.mkdir()
    (root / 'package.json').write_text('{"name":"cold-example","main":"src/index.ts"}')
    (src / 'index.ts').write_text('import {f0} from "./m0"; console.log(f0());\n')
    for i in range(2999):
        (src / f'm{i}.ts').write_text(
            f'import {{ f{i+1} }} from "./m{i+1}";\n'
            f'export function f{i}() {{return f{i+1}() + {i};}}\n')
    (src / 'm2999.ts').write_text('export function f2999(){return 0;}\n')


if __name__ == '__main__':
    main()
