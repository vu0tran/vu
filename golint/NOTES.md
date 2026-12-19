# Working on vgolint (golint/)

A map for changing vgolint without re-reading it. `README.md` says what it does and how well;
this file says where things are. Keep it current when you move things.

## Build and check

- `../vu check main.vu`: milliseconds, after every edit.
- `../vu build --release main.vu -o OUT`: build to a scratch path while comparing old and new.

## Files, in the order a run uses them

| file | what |
|---|---|
| `main.vu` | the CLI (`go list`'s build context and `go env` asked as two tasks while main walks the folders: `go_output`, `walk_roots`), `run`/`linters`/`config`/`cache` commands, workers, the per-package result cache (`spec_keys`: a package's key covers its sources and the lib hashes of its in-module imports, and `config_key`: the config tree without the diff options and `--fix`; entries `p<key>` in the `vgolint3` format with a counts line, holding a package's issues before the diff filter, which run_lint applies as it gathers them, so diff and hook runs share them); the go command's answers kept between runs (`go_key`: `b<key>` the build context, `e<key>` go env; `self_digest`: `x<id>` vgolint's own binary's digest, by `gl_file_id` in sys_glue.c); a large package's late linters (staticcheck and after) on a helper thread with a `tc.sibling` Prog (`split_wanted`, `late_part`, `late_linters`; `Spec.split` when the run has twice as many cores as packages; `VGOLINT_SPLIT=0/1`) |
| `cfg.vu`, `doc.vu`, `rx.vu` | golangci-lint's config file (YAML/TOML/JSON into one tree), Go regexps |
| `load.vu`, `pkg.vu` | finding packages as `go list ./...` does; a package's files and issues |
| `scan.vu`, `parse.vu`, `ast.vu`, `resolve.vu` | the Go scanner, parser, flat tree, go/parser's object resolution. An imported package's files are parsed with `skip` (tc.parse_src, add_src): function bodies skipped, and a composite literal with its type written keeps no elements (`[...]T` keeps them, for its length): nothing reads an imported package's values |
| `tc.vu` | the type checker: `expr(&g, fs, pi, fi, n, hint)` gives an expression's type, `obj_type`, `under`, `core`, `type_str`, `load_pkg` (keyed by import path; in an external test `x_test`'s run, `x [test]` for x with its test files and `p [x.test]` for a package importing x, as go test recompiles them: `imports_xtest`); imported packages' cache on disk (`read_dep`, `ensure_file`: a file's entry read once per run for every worker, through `mfile` by its absolute path, `# ---- the imported packages' cache`) |
| `vet.vu`, `printf.vu` | govet's analyzers; `vet.Walk` (all nodes and parents of a package, shared with staticcheck). Suggested fixes: `pkg.fix_obj`/`pkg.fixes_json` build the JSON; refactor.DeleteStmt (`delete_stmt`) and refactor.AddImport (`ai_*`) live here, shared with inline. printf's wrappers include function literals assigned to a variable or field (`candidates`, `lit_var`, `var_callee`). printf follows x/tools v0.50.0: no "arg list ends with redundant newline" any more, %d refuses pointers in go1.27 code, "(use %p for a pointer)" and a type parameter's "(contains ~T)" reasons (`tparam_terms`: tc's terms, the tildes from the constraint's syntax) |
| `vet_ns.vu` | govet's non-default analyzers on the syntax and types (atomicalign, deepequalerrors, fieldalignment, findcall, httpmux, reflectvaluecompare, shadow, sortslice), each run when `main.vet_extra` turns it on, with `settings` |
| `vet_inline.vu` | govet's inline (x/tools v0.50.0's passes/inline and internal/refactor/inline): `//go:fix inline` directives checked, constants and aliases, and calls: `analyze_callee` models the callee (a body `return exprs`, or a function with no results whose body is statements, or empty: `Ce.kind`), `inline_call` the caller (free names renamed or qualified, shadowing and version checks, parameters substituted or bound by a `var` declaration before statements, effects order, the strategies for each context, conversions where a type would change, imports added and removed). Text is printed as go/printer prints the new node (gofmt on a wrapper: `fmt_expr`, `fmt_stmts`), with go/printer's line break after a qualified result type's dot (`broken_selectors`) |
| `vet_ssa.vu` | govet's nilness and unusedwrite on `S` (SrcFuncs; nilness's dominator-tree walk with its facts stack; `core_type` is typeparams.CoreType, none for an interface without terms) |
| `sc.vu` | staticcheck's AST checks; `run` (`# ---- the driver`) calls each check; sections `# ---- CODE: what`. SA1000's pattern comes from `ir_const` (a constant, or a local the IR lifts to one) |
| `sc_g1.vu` .. `sc_g5.vu` | staticcheck v0.8.1's checks that came later: SA1xxx (g1, with text/template, time and url parsing), SA2xxx-SA4015 (g2), SA4018-SA4032 (g3, nilness over the IR model, `nil_std` table), SA5/6/9xxx (g4, its own IR model: dominators, reaching definitions, partial lifting), S1/ST/QF (g5); each `run` is called after sc.run with the package's nodes, `codes()` lists its checks |
| `vet_g6.vu` | govet's asmdecl, buildtag, cgocall, directive, framepointer, hostport, ifaceassert, lostcancel, slog, stdversion (`std_new_syms`), unsafeptr, waitgroup |
| `resyntax.vu` | Go's regexp/syntax parse checks and messages (SA1000), Unicode class names generated from Go 1.27.3's unicode tables |
| `ssa.vu`, `ssadata.vu` | the IR-modelled checks (SA4006, SA4009, SA4017; SA5011 is off, as in v0.8.1): lifted locals, liveness, phis, jump threading; std NoReturn/purity facts (generated by `tools/gen_ssadata.py` from `tools/dumpfacts`); the module's functions' facts (`body_fact`, worked out from their bodies): an exported function's in its package's table (`pk_facts`: `tc.Prog.pfacts`, a Memo keyed `"F\n"` + import path, computed in place by the first worker to need one, from the package's bodies (`body_facts`) or, for a package being linted, from the target itself (`publish`, called by main.lint_one)); others in `tc.Prog.facts`, a SharedMap keyed by `errcheck.full_name` |
| `depbody.vu` | an in-module imported package's function bodies, for the facts above (`package_body`, `body_func`): added once per worker with its declarations checked and each body checked when an analysis first reaches it (`tc.check_body`; `tc.check_bodies` for one walking the whole package: SA5012's slice facts. SA4023's imported nilness checks the asked function's body, then each function's as the analysis reads it (`sc_g3.nil_need`) and, when it reads a package-level variable's values, every body assigning to its name (`nil_glob_need`, from a syntactic index); `NS.inc` says which bodies the package's tables include). The answers that only depend on the function and its package's variant (`Pk.lkey`, load_pkg's key) go in `tc.Prog.facts` too: `p`/`n` (ssa), `N` (sc_g3.imported_nil, one Int per answer), `e`/`E` (sc_g4.needs_pairs: the package's table in `tc.Prog.pfacts`, keyed `"E\n"` + `Pk.lkey`, made by `pairs_of` or by the linted package's `share_facts`). `has_body` answers whether `body_func` would find a function without loading its package (sc_g3's call_may_flag, may_never) |
| `unused.vu` | unused (the reachability graph; staticcheck v0.8.1 with golangci-lint's six settings, `//lint:ignore U1000`, typeutil.Unify for generic interfaces, locals reported in staticcheck's node order) |
| `gossa.vu` | x/tools v0.50.0's go/ssa for the linted package, as buildssa builds it (mode 0; imports' functions from types; ctrlflow's noReturn facts through `vet_g6.obj_noreturn`): builder, emit, lvalues, blockopt, dominators, lift, numbering, function for function. One table `S` per package: values and instructions (`vk` kind, `vt` type, `vpos` offset in the function's file or -1 for NoPos, `vops` operands in Operands() order, `vi`/`vj`/`vs` per kind: a Call's invoke method, a FieldAddr's field, an Extract's index, a UnOp's op, `vnode` syntax, `refs` referrers), blocks (`bins`, `bpred`, `bsucc`, `bidom`), functions (`fns`: `Fn` with params, free vars, anons, blocks, `obj`, `sig`, `recv_t`, `synth`, `target` for wrappers). Constants are `Cst` (k: 0 zero value, 1 int (128-bit while folding: `w_*`), 2 float, 3 string, 4 bool, 5 complex), folded by `fconst`; `cst_str` is constant.Value.String, `cst_rel` Const.RelString. `dump` prints functions as ssadump does (`VGOLINT_SSA_DUMP=1`, or `=nonr` without the noReturn facts, as ssadump has none). Built for unparam, or for bodyclose in a package importing net/http; `build_pkg`'s `with_init` false leaves the package initializer empty (bodyclose alone), `lite` leaves out package-level tables of constants none of which becomes an interface value (`const_table`; off when dumping) |
| `unparam.vu` | unparam's Check on `S`: call sites, signRequiredBy/paramsRequiredBy/resultsRequiredBy, typesImplementing, dummyImpl, multipleImpls (`decl_count`: a token scan of the folder's .go files), the issues sorted by position. Result types for "N (T)" from the syntax (`syn_type`: go/types keeps alias names, byte, any) |
| `gs_ssa.vu`, `gs_ssautil.vu` | gosec's 22 SSA analyzers, after the AST rules (`gosec.run`): `S` built with `gossa.build_pkg_facts(..., facts false)` (gosec's buildSSA runs ctrlflow without facts: another package's function never counts as not returning, os.Exit included) and with the package initializer (the taint call graph's callers); `Ctx` holds SrcFuncs and the issues (a position, no end). Analyzers in ID order, the taint ones last (gosec's own order is a map's) |
| `gs_range.vu`, `gs_g115.vu`, `gs_g602.vu`, `gs_spell.vu` | G115 (integer overflow conversions) and G602 (slice bounds) on gosec's range analyzer; `gs_spell` works out whether go/types would spell a value's type `byte`/`rune` (tc merges them into uint8/int32) for G115's messages, whose spelling the first issue of a kind pair fixes for the package |
| `gs_taint.vu` | gosec's taint engine and its 11 configs (G120, G701-G710): CHA call graph over the package, sources, sanitizers, sinks. The graph's callers and its dynamic calls' candidates are `ssautil.AllFunctions`' functions only (`all_functions`: package-level functions, exported types' and runtime types' methods with their wrappers, what those refer to): a method of an unexported type called only from unreached methods has no caller and its source-typed parameters are entry points; a value method's pointer wrapper (and a promoted method's wrapper) is a caller with no callers of its own (`CG.wrapped`) |
| `gs_g113.vu`, `gs_g119.vu`, `gs_g121.vu`, `gs_g124.vu`, `gs_httputil.vu` | net/http analyzers (request smuggling, redirect header propagation, CrossOriginProtection bypass, cookies); `gs_httputil` their shared helpers, with the syntax read for aliased types |
| `gs_g118.vu`, `gs_g122.vu` | context propagation (G118) and filepath.Walk TOCTOU (G122) |
| `gs_g407.vu`, `gs_g408.vu`, `gs_g123.vu` | hardcoded nonces (G407), ssh PublicKeyCallback state (G408), TLS resumption with VerifyPeerCertificate (G123) |
| `bodyclose.vu` | bodyclose's isopen walk on `S` (SrcFuncs order: each declaration then its anonymous functions), check-consumption |
| `errcheck.vu`, `ineff.vu`, `lints.vu` | errcheck, ineffassign, the opt-in linters (lll and the depguard call among them) |
| `depguard.vu` | depguard's rule lists, gobwas/glob matching, allow/deny prefixes |
| `revive.vu`, `revive_core.vu` | revive's driver: which rules run (`conf_of`, `all_rules` in revive's order), the setup error (`setup_error`: unknown rule, exclude filters, each rule's `configure`; `cfg.Cfg.rv_err`, printed and exit 7 in main.report, JSON `Report.Error`), rules' `exclude` filters (`parse_filter`, on the absolute path), `//revive:disable` directives and the specify-disable-reason/-rule directives (`intervals`), the confidence cutoff, issues with a line range (`pkg.Issue.endp` -> `proc.Iss.lto`: printed source lines, JSON `LineRange`; `col0`: a line-only position). revive_core: `Fail`, `Ctx` (with the file's source, for Render), the arguments as golangci-lint hands them over (`atype`: the Go type a YAML scalar decodes to, `aint`, `aitems`, `agov`: fmt's %v) |
| `revive_a.vu`, `revive_b.vu`, `revive_c.vu` | revive's 23 default rules, one function each: naming and comments (a), control flow (b), errors and types (c); `names()` lists each file's rules. revive_c also has revive's own type check as the typed rules see it: `bad_pkg` (no import at all without GOROOT: `std_importable`), `gen_obj` (generated files aren't in revive's package), `tainted` (an expression go/types would leave invalid), `rv_str` |
| `revive_d.vu` .. `revive_g.vu` | the other 82 rules, each with `configure` (its Configure's error, from an `xx_opts(d, an) -> T throws` parser that `apply` reuses with a default): metrics, files and comments, add-constant (d); naming, imports, style, struct-tag, epoch-naming (e); control flow, identical-*, receivers, defer (f; `go_fmt_src`: Render of a function literal through fparse and the printer, positions hidden, `printer.tabwriter_fprint`); typed calls and API misuse (g; its own invalid-value model `inval`/`bad_vars` and `type_check_fails`, revive's first-caller type error) |
| `gocritic.vu` | gocritic's driver: `all_checkers` (go-critic v0.15.0's 108 with their tags), `conf_of` (golangci-lint's choice of checkers and its warnings/errors, params lowercased), `run` (per file, each checker, issues "name: text" with `pkg.text_fix` for fixes), `check` (the dispatcher; rule groups' reports sorted by message). ruleguard with rules: `rg_prepare` (called by main before the run, as golangci-lint builds the linter: the globs, failOn, each file loaded once; the fatal error, the files that loaded and the import paths found importable go into the config tree under `x-vgolint.rg-*`, so the cache key sees them), `rg_sets` (each package loads them again from that list), `check_rg` (the run, then sort.Slice by message: pdqsort), `rg_importable` (go/build's answer and its message: `$GOROOT not set`, the GOPATH entries) |
| `gc_core.vu` | gocritic's shared helpers: `C` (the file, its nodes, bodies, expressions and statements walked once), `warn`/`warn_fix`, params, types (`ty`, `rec_type`: the type go/types records for an untyped constant), `node_str` (astfmt), `aeq` (astequal), `side_free`, `is_type_expr`, sizes (`sizeof` as gc on arm64) |
| `gc_a.vu`, `gc_b.vu`, `gc_c.vu`, `gc_d.vu`, `gc_e.vu` | the Go checkers: the 22 default ones (a), the next 14 non-default (b: hugeParam, rangeValCopy, commentedOutCode ...), 21 more (c), appendCombine .. typeUnparen (d), boolExprSimplify on a copied tree (e) |
| `gc_rx.vu` | quasilyte/regex/syntax (the version go-critic v0.15.0 pins: lexer, Pratt parser, flat tree with spans) and the badRegexp and regexpSimplify checkers on its trees; `vgolint rx-debug FILE` prints the trees of hex-encoded pattern lines, `rx-check` runs both checkers on them; `tools/rxfuzz/` (an oracle program built from the pinned sources, `run.sh`) compares them |
| `gc_r.vu`, `gc_r2.vu` | the embedded ruleguard rule groups, matched by hand: the default ones (r) and the rest (r2) |
| `rg_gogrep.vu` | gogrep v0.5.0 (ruleguard's matcher): `transform` (transformSource: tokens back at their offsets, `$x` as `ᐸᐳxᐸᐳv`), `detect` (parseDetectingNode's templates in upstream order), the compiler to `Pat` (op/value/string program, compile.go's ops), the matcher `match_node` (`MS` state with captures, node slices as `SK_*` kinds, the partial statement-list matches, the range clause and header forms) |
| `rg_load.vu` | ruleguard's rules file loading: irconv (`convert`: matcher functions, doc pragmas, local consts, `Import`, local-function macros; Do, bundles and init mark the file `unsupported`) and the IR loader (`load_file`: parse and dsl import errors, groups filtered by enable/disable and tags, patterns through `rg_gogrep.compile`, every filter's load error, the redefinition check across files); filters live in one arena (`fop`, `fargs`, compiled regexps, type patterns `tm*`) |
| `rg_filter.vu` | ruleguard's filters (filters.go) and typematch on vgolint's types: `St` (the file, the match, the node path, deadcode, the current function, `conv`: conversion operands that go/types types as the conversion), `ev` (each filter op), `tm_match` (MatchIdentical), `sink_type`, assignability/convertibility, `has_method` (LookupFieldOrMethod) |
| `rg_run.vu` | the runner: the walk in ast_walker's order (Ident, BasicLit and FieldList pushed but not visited; IndexListExpr not walked; `if` on a constant flips deadcode), rules per node tag (stop at the first report but in blocks, clauses and the file), `render` (renderMessage: captures longest first, `$$`, fixedText, truncation), `Suggest` as a fix of the reported node, comment rules on each comment; `cbool`/`cint` fold the integer comparisons tc's constant folding leaves unknown (unsafe.Sizeof) for deadcode |
| `rg_data.vu` | ruleguard's stdinfo.PathByName and gogrep's std import table |
| `deprecated.vu`, `deprdata.vu` | SA1019's deprecation notices |
| `proc.vu` | exclusions, nolint, sorting, max-issues: what golangci-lint does with issues; nolintlint's candidates and their fixes |
| `printers.vu`, `htmltpl.vu` | output formats, byte for byte |
| `gofmt.vu` | the gofmt formatter as golangci-lint runs it: `format` (parse, rewrite rules, SortImports, simplify, print), the unified diff (`diff`, `tgs`) and golangci-lint's patch-to-issue changes (`changes_of`), `file_issues` (issues with their SuggestedFixes JSON); called from main.vu's `gofmt_issues` |
| `goimports.vu` | the goimports formatter (x/tools v0.50.0's imports.Process): `process` parses, runs fix.go (`impfix.get_fixes`, `impfix.apply`), then `merge_imports`, x/tools' own `sort_imports`/`sort_specs` (groups by `import_group` and LocalPrefix, comments moved after their spec, lines merged), `add_import_spaces`, then gofmt without -s; `pdq_sort` is Go's sort.Sort (not stable: equal specs and comments land where Go puts them); called from main.vu's `goimports_issues` (one `impenv.IEnv` per worker), metafmt and swaggo |
| `impfix.vu` | x/tools' internal/imports fix.go: `get_fixes` (its three passes: the file alone with assumed names; siblings' globals and imports, then standard-library candidates; real package names through the resolver, siblings with assumed names, then `add_external`), go/parser's identifier resolution on FT (`resolved_idents`, for the references fix.go collects), `fix_less` (sortFixes), astutil's `add_named_import`/`delete_named_import` (comments, Lparen rules, MergeLine) and `apply` |
| `impenv.vu` | the ProcessEnv and module resolver goimports works with: `go env` and `go list -m` (`init_env`, `init_resolver`: module, vendor, workspace or GOPATH mode, roots nearest first: GOROOT/src, main modules, dependencies, the whole module cache), the gopathwalk scan (`walk_root`, its skip rules), `canonical` (a folder's import path, version suffixes, replace directives), `load_package_names` (packageDirToName), `dir_exports` (a folder's exported names, parsed with fparse), `resolve_references` (candidates by distance, path length, path; the first that has every symbol); sibling files cached (`other_files`). One IEnv per fmt run or run worker: scans and package names are kept for every file it formats (golangci-lint scans again per file; the answers are the same) |
| `stdsyms.vu` | the standard library's exported names per package (x/tools v0.50.0's internal/stdlib manifest, its order), generated by `tools/gen_stdsyms.py` |
| `swaggo.vu` | the swaggo formatter (golangci-lint's swaggoswag: Swag attribute comments aligned through text/tabwriter, then imports.Process); `READ` mode reproduces the analyzer's diff of the file's slice after the in-place edits (go/printer's buffer capacity, `printed_cap`); hidden `swag-debug FILE OUT`, `swag-cap FILE...` |
| `perr.vu` | go/scanner + go/parser 1.27 with their error recovery, errors only (on FT nodes): `errors`/`errors_mode` (AllErrors, PackageClauseOnly), `list_text` (ErrorList.Error()), `describe`/`describe_source` (fparse's "OFFSET: msg" as go/parser or go/format.Source words it); runs only after fparse failed, for IsGeneratedFile's package clause, and for main.vu's typecheck issues (`parse_failed`, `add_parse_issues`); `tools/perr_cmp.sh` checks it against go/parser; hidden `perr-debug [-a] [-p] [-f] FILE...` |
| `fparse.vu` | go/parser for the printer: its own flat tree (`FT`) with every go/ast position (token.Pos: offset + 1), comment groups and lead/line comments as go/parser forms them; `npos`/`nend` are go/ast's Pos/End. Separate from parse.vu, which the linters use; it stops at the first error, and rejects whatever go/parser rejects (vgolint perr-debug -f checks that) |
| `printer.vu` | go/printer (printer.go and nodes.go, function for function), `nodeSize`'s RawFormat printer (it stops once the node can't fit), gobuild.go, text/tabwriter and the trimmer |
| `gosec.vu`, `gs_core.vu`, `gs_rules.vu`, `gs_zx.vu`, `gs_zxdata.vu` | gosec v2.29.0 (golangci-lint 2.14.0's glue: `gosec.run`): the settings into gosec's Config (`conf_of`; viper's types matter: G101's thresholds and the G30x modes count only when quoted), the rules walked over every file (generated ones too) in ast.Walk's order (`gs_rules.visit`, one function per rule; on one node they run in ID order, where gosec uses its map's order, so golangci-lint's pick between two issues on one line varies from run to run), `#nosec` through go/ast's CommentMap on fparse's tree (`comment_map`, `ignores_of`: only for files that mention the tag); gosec's helpers (GetCallInfo, TryResolve, the import tracker) in gs_core; G101's entropy is zxcvbn-go v1.0.4 (`gs_zx.entropy`, its lists and keyboards generated into gs_zxdata by `tools/gen_zx.py`). The SSA analyzers are in `gs_ssa.vu` (below); `gosec.missing` lists any left out of `gs_ssa.implemented` |
| `gofumpt.vu` | gofumpt v0.12.0 (`format`, `file`: its rules in its order, on fparse's tree and line table; `lang_of`, the Go version from `run.go` or go.mod); the `extra` rules (group-params, clothe-returns); called from main.vu's `gofumpt_issues` |
| `gci.vu` | gci v0.13.7 as golangci-lint 2.14.0 runs it: sections (`parse_sections`, golangci-lint's default-tail quirk in metafmt's `gci_sections`), `custom-order`, `no-lex-order`, `localmodule` (`go env GOMOD`), the standard list of Go 1.27 (`std_list`); `load_format` is gci's own import parser (its offsets include one byte past each spec), then gofmt without -s |
| `golines.vu` | golines v0.15.0's shorten.Process: rounds of `annotate` (`//golines:shorten:N` lines), `format_file` (golines' format.go on fparse's tree: `owner`/`tail` are the nodes whose Start/End decorations end with an annotation), then the line breaks it sets turned into text edits (`apply_spaces`) and the file printed; struct tag alignment (`format_struct_tags`, ldez/structtags' parser), `shorten_comments`. dave/dst's restorer is emulated where it shows: comment attachment (`hanging`: comments that become a statement's End decorations; `outer_end_kind`: a same-line comment moved below a value spec lines up as its Comment field), annotations indented as their node, doc comments not reformatted (`FT.nodoc`) unless the file has an import block (go/format.Node prints it twice) |
| `metafmt.vu` | golangci-lint's MetaFormatter: the formatters' order (gofmt, gofumpt, goimports, swaggo, gci, golines), each one's settings from `formatters.settings` (`fcfg`), `format` applies the enabled ones to one file with golangci-lint's warnings; shared by `fmt` and `run --fix` |
| `fmtcmd.vu` | `vgolint fmt`: its pflag parsing and help, the walk (filepath.Walk order, vendor/testdata/dot folders skipped), `formatters.exclusions` (paths, generated), `--diff`/`--diff-colored` (chroma's escapes)/`--stdin`, exit codes |
| `cli.vu`, `clihelp.vu` | cobra/pflag: root pre-parse (help/verbose/color over all argv, unknown short flags), command lookup, flag specs read from the help text (plus vgolint's own `--no-cache` for run), `report` (Error:/usage/terminated, rc 3), `prepare`; help texts and completion scripts generated from the reference binary by `tools/genhelp/genhelp.py`. main.vu's hidden commands (`*-debug`, `rx-check`, `swag-cap`) bypass it |
| `migcmd.vu` | `migrate`: viper discovery, parse and decode errors, format/version checks, schema validation, backup with the same mode, warnings, output naming, source removal, donation box, `-v` lines |
| `migrate.vu`, `migdata.vu` | v1 tree (Go number and timestamp parsing, mapstructure decoding with weak typing) to v2 config: conversions generated by `tools/genmigrate` plus hand-written ones (issues, depguard, gocritic, revive, staticcheck...) |
| `menc.vu` | encoders: yaml.v3's emitter, go-toml v2's encoder, encoding/json (through the YAML round trip) |
| `jschema.vu`, `schemadata.vu` | the v1 JSON schema (draft 7, santhosh-tekuri's DetailedOutput leaves, keyword locations percent-encoded); schema compacted by `tools/genschema/genschema.py` |
| `misccmds.vu` | `formatters` (text/JSON) and `custom` (`.custom-gcl` lookup, YAML errors, Validate) |
| `doccmt.vu` | formatDocComment with go/doc/comment's parser and Printer.Comment (only what changes the text: curly quotes, list and code indentation, headings, link definitions moved to the end) |
| `tail_core.vu` | the long tail's shared helpers: `L` (a package's issues), `report`/`report_fix`, settings (`sint`, `sbool`, `sstrs`, `sis`), `node_text` (go/printer's text of the fparse node at an offset range) and `node_text_flat` (format.Node with an empty FileSet: no line breaks) |
| `tail_a.vu` | the first batch: asasalint, bidichk, canonicalheader, cyclop, durationcheck, err113, errname, forbidigo, funlen, gocognit, goconst, godot (errorlint and exhaustive call out to `errorlint.vu`, `exhaustive.vu`); `names()` = `cfg.tail_a()`; `run_error` gives golangci-lint's runner error (exit 3) for a bad forbidigo pattern or godot exclude |
| `rxsyn.vu` | Go's regexp/syntax Parse (Perl flags) and Regexp.String, for forbidigo's `(# comment)` messages |
| `tail_b.vu`, `tail_b2.vu`, `exstruct.vu`, `exstruct4.vu`, `dupl.vu`, `dupword.vu`, `errchkjson.vu` | the second batch (`cfg.tail_b()`): gochecknoinits .. gosmopolitan, decorder, embeddedstructfieldcheck and gomodguard v1 (tail_b2), exhaustruct_v5 (exstruct), exhaustruct v4 (exstruct4: its configuration errors are checked in `main.vu` before loading, as golangci-lint fails at linter build), dupl (its suffix tree and SHA-1 grouping; issues with no column: `Issue.nocol`), dupword (Unicode tables in `dupword_data.vu`), errchkjson and containedctx |
| `tail_c.vu`, `ginkgo.vu`, `modern.vu` | the third batch (`cfg.tail_c()`): arangolint, clickhouselint, grouper .. musttag; ginkgolinter; modernize (x/tools v0.50.0, one function per analyzer; `done()` lists all 26; embedlit last in the file) |

To find a check: `grep -n 'SA4006\|"S1002"' *.vu`.

## The long tail (tail2.vu, t2*.vu)

The optional linters from nestif to zerologlint (golangci-lint 2.14.0's second half of the
alphabet) each live in one `t2_NAME.vu` (a few under a shorter name: `t2_nonamed` nonamedreturns,
`t2_parallel` paralleltest, `t2_testable` testableexamples, `t2_testify` testifylint, `t2_wasted`
wastedassign, `t2_zerolog` zerologlint, `t2_rowserr`, `t2_sqlclose`, `t2_usvdata` usestdlibvars'
generated tables, `t2_strcase` an ettle/strcase v0.2.0 port, `t2_unqdet` unqueryvet's three
file-level detectors: n1detector, sqli_scanner and tx_leak_detector, on types.Info when golangci-lint
loads types and on go/parser's `ast.Ident.Obj` when it doesn't). `tail2.vu` is the driver:

- `names()` (the ones on the syntax and types, run by `run` from main.lint_one with the package's
  `vet.Walk`) and `ssa_names()` (on the SSA: `run_ssa`, sharing the one build per package with
  bodyclose/unparam; `gossa.build_blanks` adds the functions named `_` after the others ran,
  wastedassign uses `gossa.build_pkg_naive`: NaiveForm without noReturn facts). `cfg.tail2_names()`
  lists them all for `implemented()`.
- Errors golangci-lint stops with: `config_err` (pre-run, e.g. nilnil's checked-types, reassign's
  pattern), `run_err` (the runner's two lines and exit 3: testifylint, sloglint, testpackage,
  varnamelen), `build_err` (thelper's all-off fatal). `missing(c)` names settings not implemented,
  printed with the skipped-linter warning (none left: unqueryvet's `custom-rules` is accepted and,
  as in golangci-lint, has no effect: only unqueryvet's LSP server reads it).
- `needs_resolve(c)`: linters that read go/parser's object resolution (`p.pobj`, `p.pdecl`).
- wsl (v4.7.0, the deprecated linter) is `t2_wsl4.vu`: wsl.go's processor on fparse's go/ast tree,
  file by file, with ast.NewCommentMap rooted at each block or case it looks at (every comment of
  the file is mapped: the ones before the root go to the root). Its deprecation warnings
  (`migration_warnings`, `suggestion`) are main's `deprecated_pairs`; the `[linter]` ones go to
  stderr only (tag `!linter`), as golangci-lint's JSON Warnings don't keep them.
- contextcheck is `t2_ctxcheck.vu` (an SSA linter of tail2's): run on the linted package's S; an
  imported package's facts (only the invalid ones: key, call chain) come from `tc.Prog.pfacts` keyed
  `"C\n"` + its path, computed by `dep_facts` on `depbody.package_body`'s checked copy with its own
  gossa build. Whether a package gets facts follows getPkgRoot against `cfg.Cfg.cc_roots`, which
  main fills from the walked folders before the workers start (`cc_roots`).
- `t2.vu`: shared helpers: settings (`sstrs`, `sbool`, ...), `ty`, `pkg_path`, `nm`,
  `expr_string` (types.ExprString), `node_str`, `format_node_nopos` (format.Node with a fresh
  FileSet: every position on line 0, so go/printer keeps everything on one line; printer.vu's
  `pos_for` returns line 0 for it), `glob`, `module_go_minor`/`module_path` (an absolute dir).

Things that bit: golangci-lint's issue sort is pdqsort, not stable; proc.vu emulates it only when
every issue comes from spancheck, promlinter or gocritic (doing it for all linters broke revive's
order; gocritic's checkers report in upstream's order, and with every checker on chi and x/net the
pdqsort order is golangci-lint's where the stable one wasn't). In
LoadModeSyntax (every enabled linter syntax-only) pass.TypesInfo is nil: unqueryvet's SQL builder
checks only run when some enabled linter loads types (`t2_unqueryvet.types_loaded`). Settings
lists that are empty in YAML keep the default slice (mapstructure). Several upstream analyzers
report in Go map order (varnamelen, tagliatelle, promlinter with `uniq-by-line: false`, spancheck
with two spans in one function): compare those with `uniq-by-line: false` as multisets
(`cmpm.sh` in the scratch) and run golangci-lint several times before calling a difference a bug.

## Comparing with golangci-lint 2.14.0 on the monorepo

The session's scratch `gocmp/` has the scripts: `cmp.sh TAG CONFIG PATTERN` (counts per linter, the
issues only one tool reports), `rvcmp.sh VGOLINT RULE...` (revive rules against saved output),
`fullcmp.sh DIR CONFIG` (text and JSON, as sorted issue blocks). Give golangci-lint an empty cache
for each run (`GOLANGCI_LINT_CACHE=$(mktemp -d)`): its cache doesn't notice a change of revive's
settings.

## revive

- Compare: the session's scratch `vglrv/` has `cmp.sh DIR` (both tools, text and JSON, stderr, exit
  code; `CFG=` a config, `NORM=1` normalizes what golangci-lint itself chooses at random:
  confusing-naming's file of a pair, package-naming's file), `rule.sh RULE [ARGS]` (one rule on the
  corpus modules), `full.sh` (eight modules, all rules and the defaults, GOROOT unset and set),
  `sink.yml` (35 rules with arguments). Run golangci-lint with GOROOT unset and set: revive's typed
  rules differ (revive_c.bad_pkg).
- golangci-lint isn't repeatable where revive lints files concurrently with shared state
  (confusing-naming, string-format's callback), checks only the first file it lints (package-naming),
  gives its type-check error to the first caller only (epoch-naming, time-equal, inefficient-map-lookup:
  revive_g.type_check_fails takes the likelier outcome), and sorts with a comparator for which column 0
  equals every column (line-only issues land anywhere on their line).

## gofmt

- `vgolint fmt-debug [-s] [-r 'pat -> rep'] [-d] FILE` prints a file as gofmt formats it (`-d`: the
  diff and the changes golangci-lint makes issues of). `fmttest.vu` is the printer on its own:
  `fmttest cmp [-s] [-r RULE] LIST` (lines `SRC<tab>EXPECTED`) prints the files that differ,
  `bench`/`pbench LIST` time the parser, printer, tabwriter and trimmer.
- The comparison with gofmt: `tools/gofmt_gen.py NAME FLAGS FILES` runs gofmt (`$GOFMT`) on each
  file (expected outputs and a LIST for `fmttest cmp`), `tools/gofmt_mangle.py SEED OUT FILES` writes
  copies with spacing, line breaks, indentation, blank lines and comment alignment changed,
  `tools/gofmt_mangle2.py` also puts comments between tokens and generated doc comments above
  declarations. `tools/gofmt_cmp.sh DIR` compares both tools' issues (text and JSON) on a module,
  running golangci-lint with GOOS=linux GOARCH=amd64 (vgolint then takes the same build context
  from `go list`);
  `tools/fmtcases/` is a module of 40 hand-made cases for it.
- The printer keeps go/printer's quirks: nodeSize's cache keeps the first answer whatever the
  later maxSize, the comment map of a rewrite drops comments attached to replaced nodes, a doc
  comment directly above a declaration at column 1 is reformatted.

## goimports

- `vgolint imp-debug [-l PREFIXES] [-d] FILE` prints a file as goimports formats it, with the
  working directory's environment (module, module cache), as `fmt` would.
- fix.go's passes as x/tools v0.50.0 has them (impfix.vu), with the ProcessEnv golangci-lint gives
  it (impenv.vu): a fresh `go env` / `go list -m` per IEnv, the module resolver's roots (deps under
  the module cache only add errors x/tools files under "" and ignores, so the module cache scan
  finds them), no module index. Where golangci-lint iterates Go maps (stdlib candidates of the same
  name, `addStdlibCandidates`), vgolint takes x/tools' manifest order: ties like text/template vs
  html/template come out differently from run to run in golangci-lint.
- Paths: the file's folder comes from the absolute path (`fmt`: the argument as given, `--stdin`:
  the working directory), distances (`filepath.Rel` separators) from vgolint's getcwd (Go's
  os.Getwd prefers $PWD: a symbolic link in the working directory can change which of two equally
  good candidates wins).
- The comparison: `tools/imp_fixtests.py` writes the Go sources of x/tools' own imports tests as
  one package each; `tools/imp_corpus.py SEED N OUT` copies N package folders from the module cache
  and drops, thins or pads their imports; then `fmt -d`, `run` (text, JSON) and `run --fix` with
  both tools (the scratch scripts fcmp/jcmp/fixcmp do it). `tools/impcases/` (33 cases),
  `tools/imp_mangle.py`, `tools/imp_unalias.py` as before; `tools/gofmt_cmp.sh` for `run`.
- The release tags (go1.1 up to the toolchain's) come from `go list`'s build context with the
  other build tags (main.vu, `@gover=` in `c.build_tags`; load.vu `tag_true`).

## typecheck

- golangci-lint's loader parses each file without AllErrors; a package with errors (its own go
  list errors, parse errors, type errors) is "ill-typed", its errors become `typecheck` issues
  (pkgerrors: no position means line 1 of GoFiles[0], text ": " + error). Only those are printed
  then, whatever the package: pkg/result/processors/invalid_issue.go keeps the typecheck issues
  alone when there is any. Which packages have some: pkg/goanalysis/runner.go analyzes a package
  once its imports are done, and the first one whose analysis fails calls cancel()
  (runner_loadingpackage.go, analyze), so an importer of a failing package of the patterns is never
  reported, and of the others those whose analysis started first (timing). A dependency outside
  the patterns has no analysis to fail (runner_checker.go: no needAnalyzeSource): its importers
  fail in go/types, "could not import P (its first error)", nested when P fails through its own
  imports (P is type-checked from source, its export data missing: loadImportedPackageWithFacts).
  vgolint: `lint_one` sends a package with a file parse.vu rejects (or two package names:
  `mixed_packages`) to `parse_failed` (perr's errors), Res.errs `TC_ERR`; run_lint then reports the
  typecheck issues of every such package alone, plus, when a linter loads types
  (`cfg.needs_types`), the go command's compile errors of those packages (`require_compiled`).
- Strict runs (`CI`, `VGOLINT_REQUIRE_ALL`) with a types linter run `go list -e -export -deps` with
  `compile_tmpl()` (P: each package of the patterns' folder, files and imports; E/D: its Error and
  DepsErrors; Q/F/G: a dependency's imports, files and error), mapped in `compiled_issues` as
  go/packages and golangci-lint map them: the import of a dependency failing without a position as
  go/types reports it (`first_error`: the dependency's own error, else its first failing import in
  its files' order, recursively), then `first_failing` (the runner's cancel: the packages estimated
  to fail first, `est_time`); `add_parse_issues` adds the parse errors of those packages.
  `tools/tc_cmp.sh VGOLINT DIR PKG...` compares a case folder under four linter sets, strict and not.
- Other runs with a types linter build the patterns too, as golangci-lint's loader always does, but
  wait only at the end (`late` in run_lint, before the no-package check): without the result cache
  (`--no-cache`, diff runs, no go.mod in the working folder) or in a workspace (`in_workspace`), the
  strict command (`compile_cmd`) runs while the workers lint; with the cache, `go_probe` builds the
  linted folders whose build marker is missing (`go list -e -export` with the patterns' flags, -test
  included; markers `k<digest>` in the cache folder, one per folder and one for the whole run, written
  when they build): the key is the folder's specs' keys (spec_keys: sources, in-module dependencies'
  lib hashes, local replaces, go.mod/go.sum/VERSION/tags/config/binary), the hashes of the files build
  constraints leave out, `built_env_key` (the go command's environment, its go env file, the flags,
  vendor/modules.txt), the walk's names of the folder's other files (`load.Dir.other`), its assembly's
  text (`dir_listing`) and what its `//go:embed` patterns can match (`embed_listing`, with each
  entry's kind from lstat, `gl_lstat_kind`: a file replaced by a symbolic link is an irregular file
  the go command refuses). A failure there runs the strict compile as below.
- Deep nesting: a task's stack is 8 MB, and the parsers, tc and the linters recurse once or more per
  level of nesting (a 400-deep chain of func literals overflowed). `lint_one` measures each file's
  nesting first (`nesting`: brackets, or a twentieth of the operators in one statement) and over
  `DEEP` (120) returns `TC_DEEP`; run_lint (both the streamed and the cached path) lints those
  packages again on the main thread (256 MB) with `Spec.deep_ok`, no helper thread. Over `DEEPEST`
  (3000; every linter overflowed between 4000 and 6000) the package isn't linted: a warning says so,
  and the go command still builds it. The undefined-names relint runs on the main thread too.
  A package importing an in-module package nested over `DEEP` (`tc.deep_import`: its transitive
  in-module imports, `DepPkg.deep` from each dependency file's nesting) is relinted on the main thread
  as well (depbody loads such a dependency's bodies, and staticcheck's facts recurse through them);
  over `DEEPEST`, depbody leaves its bodies out.
- go/parser's object resolution (resolver.go, `maxScopeDepth` 1000): go/packages parses without
  `SkipObjectResolution`, so a file whose scopes nest over 1000 deep (func literals, blocks, if/else-if
  chains, case clauses, switch and type switch headers, for/range, func types, struct and interface
  types) bails with "exceeded max scope depth during object resolution" at the scope opening 1001
  levels down, and ParseFile returns no AST: a typecheck issue for that file only. pkg.vu's add_file
  counts the scope-capable nodes first and runs `resolve.too_deep` (the resolver's walk, depth only)
  when there are at least 1000; perr.vu's `errors_resolved` (main's parse_failed and
  add_parse_issues) gives the message at the right position, after parsing succeeded (the resolver
  never runs on a file with syntax errors). `perr-debug -r FILE` prints it.
- The test variants (golangci-lint's pkg/lint/package.go): when `go list -test` gives a package's
  in-package test variant ("P [P.test]"), filterDuplicatePackages drops the plain P from the linted
  set, so its own errors are never reported (P [P.test]'s are), and P stays only as an importer's
  dependency (its error reaches importers as "could not import P (-: # P\n...)"). Test mains
  ("P.test", package main) are dropped too (filterTestMainPackages). compiled_issues: `tested` and
  `testmain`; external test packages ("P_test [P.test]") don't replace P, and `--tests=false` /
  `tests: false` lists no variant, so P's errors show.
- A package whose imports fail: go/types gives each failing import a fake package named by the
  path's last element, so a use of the real name where it differs (".../functions-go" used as
  `functions`, ".../m/v2" as `m`) is also "undefined: NAME" (main's `fake_undefs`, after go/parser's
  object resolution of the file). The follow-on errors of a fake package's types (a method promoted
  from an embedded interface of a missing package) aren't reproduced. A file whose dot imports all
  fail: every name go/parser leaves unresolved that nothing declares is undefined. Those errors are
  ordered as go/types reports them (`undef_rank`: types and methods' signatures, other package-level
  declarations, method bodies, other bodies; in a body each statement before its function
  literals), and the package's "could not import P (f.go:L:C: ...)" errors after them
  (extractErrors' stackCrusher): the first on a line is what uniq-by-line keeps, the first three
  what max-same-issues keeps. A composite literal of such an invalid type has its elements checked
  without one: each element literal with its type elided is "missing type in composite literal"
  (`missing_types`).
- Not reproduced: when a package is ill-typed, golangci-lint's runner cancels the run's context
  (runner_loadingpackage.go, `analyze`: `cancel()` after an action fails), so the packages not yet
  started report nothing, typecheck errors included (read from the source, not traced). Which
  ill-typed packages show is scheduling: noinlineerr v1.0.6 printed 2, 4 or 6 issues over 6 runs;
  cyclop v1.2.3 printed only cmd/cyclop's 2 in 8 runs where vgolint prints all 4.
- copyloopvar and intrange below Go 1.22 are Noop linters in golangci-lint: each logs "this linter
  is disabled because the Go version (V) of your project is lower than Go 1.22" when the runner
  runs it, in linter name order around goanalysis_metalinter's warnings, typecheck failures or not
  (`noop_warnings`).
- Undefined names (tc.vu `Pk.undef`: a target's identifier no scope declares, in a file with no dot
  import, no cgo and every import loaded): `lint_one` returns `TC_UNDEF` before any type-dependent
  linter runs (gossa and the SSA linters index objects by those identifiers), and run_lint has the
  go command build those packages (`go list -e -export -deps`): its errors end the run as typecheck
  issues; a package it builds (tc was wrong) is linted again with `Spec.force`. gossa's `emit_load`,
  `emit_store`, `ad` and `lv_type` still take an unresolved identifier (a dummy local) rather than
  index with -1 (`VGOLINT_UNDEF_SKIP=0` runs them on such packages, for testing).
- The fast path (`fast_on` in run_lint, not in strict runs, `VGOLINT_FAST=0` turns it off): a folder
  whose marker is missing isn't built when vfy.vu finds every change since the last successful build
  certain to compile. go_probe writes a snapshot (`s<digest>` in the cache folder, per working folder,
  patterns and tags) after each build that succeeds: the build setup's digest (`frame`: env key,
  go.mod, go.sum, VERSION, tags, each folder's specs, files, out-of-pattern module imports
  (`spec_keys`' xl/xt), ignored files' hashes and other files' names) and each linted file's hash and
  `vfy.shape_of` (header, declarations with bodies cut out, bodies, trailing directives: tokens,
  comments only when directives). run_lint compares the snapshot with this run (any folder with
  assembly, C, objects or a vendor folder: no fast path), lint_one's `fast_check` diffs each changed
  file's shape (`shape_diff`: only changed bodies and new plain functions pass) and checks them with the
  worker's type checker (`vfy.check_file`: `verify_func` on the body, a new function's name unique and
  unexported and no import's name, the file's imports still used, no initialization cycle possible), and
  go_probe waits for that answer (`fastv`) before building. A fast run writes no markers and no
  snapshot: the next one diffs against the same build. A package with undefined names is never
  certain. `VGOLINT_T=1` prints `T fast check` and `T fast path` with the reason.
  What cmd/compile rejects beyond go/types (its noder, walk and ssagen errors in Go 1.27.3's
  src/cmd/compile) is refused, not checked: the language version (go.mod's go below 1.21, or a file
  with a go1.N build constraint: vfy accepts nothing newer than go1.21's language); print/println of a
  struct or array (walk: illegal types for operand); every type a body mentions over 64 KB, or a body
  of over 20000 nodes (chan/map element too large, type too large, stack frame over 1 GB); directives
  (in a changed body, before a new function: kind `e` in the shape; anywhere else they change the
  shape); a body file that fparse.vu (go/parser's port) doesn't parse cleanly (parse.vu accepted `a,
  b++`, `c, c <- 1` and `go 1`; it now reports them too); new function names that aren't ASCII and
  lower case or `_` first (go/token.IsExported: a dot import elsewhere could see an upper-case
  Unicode one). The rest of cmd/compile's own errors are for the runtime, cgo, assembly, wasm and
  internal types, all refused before vfy runs. A non-test file is checked with the package's
  in-package tests (tc's test variant), which `go build` of the plain package doesn't have: a changed
  body that names anything a _test.go file of the package declares is refused, and so is every
  non-test change when such a file declares a method (an interface could be satisfied only with it).
  Unexported fields in a composite literal are judged by each field's package (`opkg`), not the
  type's name (`type MS sub.S` has sub's fields).
  `tools/fast_harness.py` primes a share of its trials (`HARNESS_PRIMED`): declarations added and
  built first (test-only names and methods, `type vglMS pkg.T` over another package's struct), then
  a body changed to use them.
  vfy.vu is a strict checker of one function body against tc's answers: it says "" only for what it
  checks fully as the compiler would (no generics, no local types or constants, labels, select,
  goto...), else why not. `VGOLINT_VFY=all` prints its answer for every function (`V` lines).
  `tools/fast_harness.py` is its mutation harness (seeded mutations of module copies; a miss is a
  certain verdict on code the go command rejects).
- Setup failures (main): the build-context probe (`go list ... runtime`, now through `go_stdout` for
  its status) failing means the go command can't load anything: `go_setup_fail` re-runs go/packages'
  first queries (types: `go list -f "{{context.GOARCH}} {{context.Compiler}}" -- unsafe`, whose error
  wins; syntax-only: the GO111MODULE=off version query, then the list itself) and prints golangci-lint's
  `Running error: context loading failed: ...` (exit 3), after `goenv_failed`'s three lines when `go
  env` fails too. An unknown GOARCH: go/packages' sizes error. GOMOD is asked (`module_mode_plain`
  false: no go.mod above, GO111MODULE off/auto/odd, or a go env file setting it); empty means GOPATH
  mode: gci's and gomod_salt's warnings. compiled_issues: the go command failing with no package
  listed is fatal only for syntax-only linters (go/packages tolerates it with export data: no package,
  exit 5). `cfg.check_go_version`: goutil.CheckGoVersion (run.go or go.mod above go1.27).
- Syntax-only runs, and the cgo, cycle and missing-import checks: `go_probe` (a task started with the
  workers, waited for before `report`) asks the go command only when a package could fail to build: it reads the linted files' import clauses (from
  main's sources in a cached run) and those of the module's packages they import, then decides: an
  import cycle (`has_cycle`, `test_cycle` for a package's own tests), an import of the module or the
  standard library with no folder, an imported package nothing builds in; the other modules'
  imports' dependencies (`go list -e -deps`, cached as `g<hash>` in vgolint's cache folder under the
  imports, go.mod, go.sum and the build context) for the packages with cgo files and those that
  don't load; the cgo packages built (`go list -e -export`). Only a failure there runs the strict
  compile. Linters that only parse (and formatters alone): golangci-lint's loader runs `go list
  -compiled` (cgo runs, no export data, no imports): the linted cgo packages and cycles only, D lines
  ignored, no import graph in `first_failing`. `VGOLINT_GO_PROBE=0` turns it off, `VGOLINT_T=1`
  prints its steps.
- An import cycle outside strict runs: the facts worked out from a module package's bodies for its
  importers (ssa's `pk_facts`, sc_g4's pairs, contextcheck's) skip a package in a cycle
  (`tc.in_cycle`, answered once in pfacts): working its facts out would ask the Memo for its own.
- load.vu's `good_constraints` drops a file importing "C" when cgo is off (`@cgo=0`), as go/build.
- `tools/gocases.sh VGOLINT` runs `tools/gocases/` (each folder a module, `.go.in` files, `args`,
  `env`, `_prime/`), plain, with CI=true and with the result cache (cold, then warm), against `out.want` from `tools/gowant.sh GOLANGCI_LINT`; keep only
  cases golangci-lint answers the same way on every run (one failing package, or one clearly first).

## Helpers in sc.vu

`k(g, pi, n)` (kind), `nm(g, pi, n)` (name), `unparen`, `fmt_expr` (as go/printer prints it),
`obj_of(g, pi, n)` (the object an identifier refers to), `callee_name(&g, fs, &c, call)`
(`"strings.TrimSpace"`, `"(*bytes.Buffer).Write"`), `is_blank`, `may_side_effect`, `refers_to`,
`report(g, &c, n, code, msg)`. `vet.callee(g, pi, call)` gives the called function's object. `vet.sub(g, pi, n)` is n's subtree in preorder (a run of the target's kept `walk_pkg`, else walked): use it rather than `vet.preorder(g.pk[pi].t, [n])`.
Several names repeat across modules (`report` in sc.vu, lints.vu and pkg.vu): check the module
you're in; `../vu check --dups main.vu` lists every such name.

## Adding a staticcheck check

1. Read the check in honnef.co/go/tools v0.6.1 (and its testdata) first.
2. Add `fn sXXXX(...)` in its own `# ----` section of sc.vu (ssa.vu when it needs the IR's
   liveness or values), and call it from `run`.
3. Make a case file under the synthetic corpus (the session's scratch `gocorpus/synth/`) with
   both what fires and what mustn't, and compare with golangci-lint (`tools/scen.sh DIR run`).
4. Run the corpus comparisons below; then the speed check.

## Parity and speed tools (tools/)

These read the session's scratch folder (`tools/env.sh` sets `$S` and Go's environment).

| tool | what |
|---|---|
| `gd.py [-r key] [REPO...]` | the 21-repo corpus: vgolint vs saved golangci-lint findings, per check |
| `cmp_cfg.py`, `own_cmp.py` | any config; each repo's own config, printed blocks in order |
| `scen.sh DIR ARGS...` | one command line, both tools: stdout, stderr, exit code |
| `bench2.sh DIR...`, `bench_edit.sh` | wall time, cold and cached; after editing one file |
| `bench_hook.sh MODULE N FILE...` | a pre-commit hook's run (`--fix --new-from-patch --whole-files`) on a git copy of a module, FILEs edited uniquely each run; `VG`, `GCL`, `CFG` |
| `gen_lintersdb.py`, `gen_misspell.py`, `gen_ssadata.py`, `gen_zx.py` | generated tables (`gen_zx.py ZXCVBN_DIR OUT.vu`: zxcvbn-go v1.0.4's word lists and keyboards for gosec's G101) |
| `parity.sh DIR ARGS...` | `GCL=` golangci-lint, `VGL=` vgolint: both in DIR with ARGS, text then JSON, stdout, stderr and exit code compared (`OUT=` keeps the outputs) |
| `gocases.sh VGOLINT`, `gowant.sh GOLANGCI_LINT` | `tools/gocases/`: packages the go command can't build (cgo, cycles, missing imports, compile errors), the go command failing (go.mod/go.work, GOFLAGS, GOTOOLCHAIN, ...), no module, GOPATH mode; plain, CI=true and cached (cold, warm; `_prime/`: an edit after a clean run), against golangci-lint's output |
| `variants.sh VGOLINT` | `tools/variants/` (an external test importing a package that imports the tested one) with -j 1 to 4: must find nothing |

The x/ modules comparison (`gox/cmp.py`) is in the scratch folder too.

gosec: compare with `--enable-only gosec` and `--uniq-by-line=false` (`includes` to look at some
analyzers; several golangci-lint runs at once need `--allow-parallel-runners`), and expect
golangci-lint itself to vary from run to run in these places: which of two rules or two SSA
analyzers on one line reports first (so which one uniq-by-line keeps), which of several issues of
one line G602, G124 and G123 keep (their map's order), and, where a file has several `#nosec` ranges that overlap an issue's lines
(G116's whole-file range), which range decides (gosec adds and looks up its ignore ranges in the
order it iterates a CommentMap, a Go map; vgolint uses the nodes' order). Run golangci-lint a
few times before calling a difference a bug.

## What more workers cost (measured)

On x/tools (`run --no-cache --no-config --default=standard ./...`, `VGOLINT_DEP_CACHE=0`, M1, medians
of 5): -j 1 10.10 G instructions, -j 4 11.14 G, -j 10 11.65 G. Running the -j 10 split with its 10
workers one after another (each given only its own region, main waiting for it: a throwaway patch to
`stream_lint`) took 11.80 G: the threads themselves cost nothing measurable (no spinning, no malloc or
Memo contention in instructions; contention shows only as time: sys 0.16 -> 0.28 s). All of it is work
each worker's own `tc.Prog` repeats: the 10 workers load 2,300-2,380 packages (4.2 M nodes) where the
one loads 933 (1.44 M nodes), `ast.append` copies 4,306 files' trees instead of 1,476,
`add_target_shared` (an in-module import's bodies) runs 266 times instead of 151, and the memory
(1.05 GB against 0.47 GB) costs about 31,000 more page faults, about 7,300 kernel instructions each
(0.23 G). Of the rest, by time samples: about 40% the in-module imports' bodies for the shared facts
(`body_fact`, `imported_nil`, `needs_pairs`: answers are shared per function, but loading and checking
the package they come from isn't, so a worker asking about another function of the same package loads
it again), 30% the imported packages' declarations (`ensure_file`, `load_pkg`), the rest spread over
lint_one. Tried and dropped: each worker linting its own region whole in deps-first order (as the
single worker does) saved 0.15 G at -j 10 but made it 10% slower in wall time; a global deps-first
order cut into regions saved nothing when the workers run together.
What would remove it: imported packages checked once for the run into a frozen, shared tree and object
table the workers read (instead of one copy per worker), or, smaller, an in-module package's facts
worked out for all its functions at once by the first worker that loads its bodies (a Memo by
`Pk.lkey`, so the others wait for it rather than load the package again).

After the per-package tables (`tc.Prog.pfacts`, round vu-share10): -j 1 9.63 G, -j 4 10.62 G, -j 10
11.05 G; body packages loaded 109 times at -j 1 and 167 at -j 10 (86 of those for sc_g3's nilness,
whose answers are per function and per variant: a table per package costs more than it saves, since few
of a package's functions are asked about). The declarations each worker loads (0.45 G at -j 10) stay:
sharing them needs object, type and node ids every worker agrees on, which the lazy loader doesn't give.

Round 2 (vu-share10): imported nilness checks only the bodies its answer reads (above): -j 10 11.01 →
10.91 G, -j 1 within the noise. Counted on x/tools: the bodies it alone checked were about 2,950 at -j 1
(every body of each package it asks about); now 126, with the rest checked anyway by `fn_noret`
(body_facts, about 1,560) and `pairs_of` (about 1,390). The nilness answers themselves cost about the
same at -j 1 and -j 10 (216 and 223 analyses, 64 and 72 package loads for them): they're not repeated
work, so sharing them can't remove much. What -j 10 repeats is (by package loads with reasons) the
exported facts of packages no worker has linted yet (`pk_facts`: 23 loads at -j 1, 71 at -j 10, since
stream_lint hands out folders by path, not deps first) and the imported declarations. Tried and dropped:
the exported facts per function in `g.facts` instead of a table per package (so an early asker checks
only what it reads): +0.13 G at -j 10 (workers asking at once each work the same answers out). Ids per
package (a package's declarations checked once, by a Memo keyed by package, into a frozen table): every
id column (`ok`, `otype`, `odecl`, `opkg`, `oname`, `oorig`, the type columns, `use`/`sobj`/`skind` per
node) is indexed by a worker-global Int, and types are interned per worker (`tc.intern`, compared by
id); a shared table would need two-part ids or a per-worker translation at every read across 30,000
lines of checker and linters, and the gain is bounded by the declarations' 0.45 G at -j 10.

Round 21D (measured on the bench workload, `bench/run.py`, 5 runs): where the -j 10 extra goes now.
Time samples (`vu build --profile`, -j 1 against -j 10): the imported files' parsing is shared already
(`dast`); what each worker repeats of an imported file is `add_parsed` (ast.append: 24 samples at -j 1,
86 at -j 10) and only a little checking (`collect_file` 0 to 8); the rest of the gap is the in-module
bodies and facts above (`ssa.pk_facts` from bodies, `sc_g4.sa5012`, `sc_g3.nil_func`). Appending every
imported file twice (a throwaway patch) cost +0.04 G at -j 1 but +0.27 G at -j 10: at -j 10 most of a
copy's cost is the memory it touches (page reclaims 28,700 at -j 1, 59,700 at -j 10, each a few
thousand kernel instructions, which `instructions retired` counts). The copies were mostly tables:
package-level composite literals (x/tools' internal/stdlib manifest, 740 KB, copied by 5 workers;
unicode's tables), whose elements nothing reads. Dropping them from imported trees: 3.22 M to 2.52 M
nodes in the 10 workers, page reclaims 59,700 to about 51,000, -j 10 10.42 to 10.04 G, -j 1 9.18 to
9.02 G. Skipping function literals' bodies in imported trees as well measured within the noise (not
kept).

Sharing the checked declarations themselves, considered again: a base `tc.Prog` built once and copied
into each worker (`copy(base)`: the ids then agree) needs the base before any worker starts, i.e. serial
after `go list` (GOROOT, the tags), and it can't know which packages and files the workers will ask for
until they read their imports; the copy costs each worker the memory it touches, which is most of what
the duplication costs. What would make it cheap is a list (and so an Ast or a Prog) that starts as a
frozen shared prefix and grows privately: reads index the shared part or the own part transparently,
`push` goes to the own part (a frozen base Prog every worker extends without copying). Vu's `Shared`
values are read-only and `copy` is deep, so today it's either copied or not extendable.

## The SSA (gossa.vu) against go/ssa

`ssadump -test -build=F ./...` (x/tools v0.50.0's cmd/ssadump, built in the session's scratch) prints
every function; `VGOLINT_SSA_DUMP=nonr vgolint run --no-cache --no-config --enable-only unparam ./...`
prints vgolint's to stderr in the same form. The scratch's `ssacmp.py THEIRS MINE N` compares them
function by function (registers renumbered, wrappers named as go/ssa names them) and prints the first
N differing. Across the 30 modules of the http corpus: 20,683 functions the same, 295 differing (left:
`$bound`/`$thunk` wrappers named relative to the package, escape decisions (`local` vs `new`) and the
register order that follows in a few x/tools functions, range-over-func `jump` variables, package
init order, `complex(0, 0)` not folded). The linters' parity is checked on their output (`ucmp.sh`,
`both.sh`: golangci-lint and vgolint on the same module, text, JSON, stderr and exit code).

## Formatters

- `fmt`, `run` (issues "File is not properly formatted") and `run --fix` all go through metafmt.vu's
  chain; `run` gives each formatter's issues from `gofmt.issues_of` (the diff of the file against
  its formatted text).
- The comparison: `vgolint fmt -d` and golangci-lint's over copies of x/tools v0.50.0, x/net,
  x/crypto and x/mod (2370 files) per config, then `run` text/JSON and `run --fix` on each module.
  Two golangci-lint processes can't run at once ("parallel golangci-lint is running"): run the
  reference ones one after another.
- golines: when a case differs, print each round's annotated and edited text (a temporary eprint
  in `format`) and compare with what dst would restore: most differences were in where dst attaches
  a comment and the column it gives it (go/printer's writeCommentPrefix applies a pending unindent
  only to a comment aligned with the next token).

## --fix

- `--fix`: `apply_fixes` in main.vu ports golangci-lint's fixer (pkg/result/processors/fixer.go): every issue with text edits (`Issue.fix`, made with `pkg.text_fix` or `pkg.delete_fix`) and every formatter issue is left out of what's printed; per file, the edits are grouped by linter, a linter whose own edits overlap is skipped there (warning with the two edits as diffs, `conflict_text`), then of two linters whose edits overlap the first by name; the rest are applied and the file formatted. It checks each file's source hash. `report` then prints the first pass's remaining issues; nothing is linted again. The edits themselves must be upstream's to the byte (a different but equivalent edit can conflict where upstream's don't): whitespace inserts at the first statement and replaces blank runs with one newline, nolintlint deletes just the directive.
- `tools/fixtest.sh` runs each `tools/fixcases/` folder; `tools/fixwant.sh GOLANGCI_LINT` writes the expected files from golangci-lint itself.
- Typecheck (strict runs): `compile_packages` runs `go list -export` through `sh` for its output and status; `require_compiled` turns each "# PKG" block into one `typecheck` issue on the package's first file (`pkg_first_file`: by name, after build constraints; the tests' for "P_test [P.test]"), and `report` prints those alone. A pattern naming a missing folder is an error line, and the run goes on with the others (golangci-lint then drops the typecheck issues).
