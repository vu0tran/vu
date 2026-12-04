"""Build just the linked syntax rules from the verified Oxc source archive."""
from pathlib import Path
import re
import shutil
import sys

root = Path(sys.argv[1])
src = root / "crates/oxc_linter/src"
crate = root / "crates/oxc_react_compiler"
examples = crate / "examples"
ts = Path(__file__).resolve().parents[2] / "ts"

shutil.copy(ts / "linked_react.rs", examples / "vu_react.rs")
shutil.copy(ts / "linked_rules.rs", examples / "linked_rules.inc")
manifest = crate / "Cargo.toml"
extra = {
    "itertools": "", "lazy-regex": "", "phf": ', features = ["macros"]',
    "schemars": "", "serde": ', features = ["derive"]', "serde_json": "",
}
text = manifest.read_text()
deps = "\n".join(f"{name} = {{ workspace = true{features} }}" for name, features in extra.items())
text = text.replace("[dev-dependencies]", "[dev-dependencies]\n" + deps)
text = text.replace("oxc_str = { workspace = true }", 'oxc_str = { workspace = true, features = ["serialize", "schemars"] }')
manifest.write_text(text + '\n[[example]]\nname = "vu_react"\ncrate-type = ["staticlib"]\n')

# Only add edges to dependencies already in the upstream workspace lock.
lock = root / "Cargo.lock"
text = lock.read_text()
start = text.index("dependencies = [\n", text.index('name = "oxc_react_compiler"')) + len("dependencies = [\n")
end = text.index("]", start)
names = set(extra) - {"schemars"} | {"oxc-schemars"}
lines = text[start:end].splitlines() + [f' "{name}",' for name in names]
lock.write_text(text[:start] + "\n".join(sorted(lines)) + "\n" + text[end:])

def functions(file, names):
    text = (src / file).read_text()
    for name in names:
        start = text.index("fn " + name)
        yield "pub " + text[start:text.index("\n}", start) + 2]

# Parser module entries expose name fields instead of the linter's accessors.
nextjs = (src / "utils/nextjs.rs").read_text().replace(".name()", ".name.as_str()")
(examples / "nextjs.inc").write_text(nextjs)
utilities = [
    "use std::borrow::Cow;",
    *functions("utils/react.rs", ["is_react_hook(", "is_react_hook_name", "is_react_component_name"]),
    "use oxc_ast::ast::*;",
    "use oxc_span::ContentEq;",
    "use crate::{LintContext, Settings as OxlintSettings};",
    'const PRAGMA: &str = "React";',
    *functions("utils/react.rs", ["get_element_type", "get_jsx_element_name", "get_jsx_mem_expr_name", "is_react_function_call"]),
    *functions("utils/react.rs", ["has_jsx_prop_ignore_case", "get_prop_value", "get_jsx_attribute_name",
                                  "get_string_literal_prop_value"]),
    *functions("utils/unicorn.rs", ["is_same_expression", "is_same_member_expression"]),
]
(examples / "helpers.inc").write_text("\n".join(utilities))

ids = re.findall(r"lmeta\.M_([A-Z0-9]+)_(\w+)", (ts / "linked_rules.vu").read_text())
modules, calls = [], []
for idx, (plugin, name) in enumerate(ids):
    name = name.lower()
    path = "rules/" + plugin.lower() + "/" + name + ".rs"
    typ = re.search(r"impl Rule for (\w+)", (src / path).read_text())[1]
    modules.append(f'#[allow(unused_imports, unfulfilled_lint_expectations)] #[path = "../../oxc_linter/src/{path}"] mod {name};')
    calls.append(f"check::<{name}::{typ}>(ctx, config, {idx})?;")
(examples / "registry.inc").write_text("\n".join(modules) +
    "\nfn syntax_rules(ctx: &LintContext, config: &serde_json::Value) -> Option<()> {\n" +
    "\n".join(calls) + "\nSome(())\n}")

(examples / "ast.inc").write_text("\n".join(functions("ast_util.rs", [
    "iter_outer_expressions", "outermost_paren_parent", "get_function_like_declaration", "is_node_call_like_argument"
])))
