use std::{
    ffi::{CString, c_char},
    fmt::Write,
    slice, str,
};

use oxc_allocator::Allocator;
use oxc_diagnostics::JSONReportHandler;
use oxc_parser::Parser;
use oxc_react_compiler::{
    CompilerOutputMode, EnvironmentConfig, ExhaustiveEffectDepsMode, PluginOptions,
};
use oxc_semantic::SemanticBuilder;
use oxc_span::SourceType;

#[macro_export]
macro_rules! declare_oxc_lint {
    ($($tokens:tt)*) => {};
}

include!("linked_rules.inc");

fn options() -> PluginOptions {
    PluginOptions {
        output_mode: Some(CompilerOutputMode::Lint),
        flow_suppressions: false,
        eslint_suppression_rules: Some(vec![
            "react-hooks/exhaustive-deps".into(),
            "react-hooks/rules-of-hooks".into(),
            "react/exhaustive-deps".into(),
            "react/rules-of-hooks".into(),
        ]),
        environment: EnvironmentConfig {
            validate_ref_access_during_render: true,
            validate_no_set_state_in_render: true,
            validate_no_set_state_in_effects: true,
            validate_no_jsx_in_try_statements: true,
            validate_no_impure_functions_in_render: true,
            validate_static_components: true,
            validate_no_freezing_known_mutable_functions: true,
            validate_no_void_use_memo: true,
            validate_no_capitalized_calls: Some(vec![]),
            validate_hooks_usage: true,
            validate_no_derived_computations_in_effects: true,
            validate_exhaustive_memoization_dependencies: true,
            validate_exhaustive_effect_dependencies: ExhaustiveEffectDepsMode::All,
            ..EnvironmentConfig::default()
        },
        ..PluginOptions::default()
    }
}

fn lint(source: &str, path: &str, config: &str, js_rules: bool) -> String {
    let allocator = Allocator::default();
    let kind = SourceType::from_path(path).unwrap_or_else(|_| SourceType::tsx());
    let parsed = Parser::new(&allocator, source, kind).parse();
    if !parsed.diagnostics.is_empty() {
        return String::new();
    }
    let semantic = SemanticBuilder::new()
        .with_build_nodes(true)
        .build(&parsed.program)
        .semantic;
    let Ok(config) = serde_json::from_str::<Value>(config) else {
        return String::new();
    };
    let mut out = String::from("[");
    let component = [".vue", ".astro", ".svelte"]
        .iter()
        .any(|ext| path.ends_with(ext));
    if config["compiler"] == true && !component && !path.contains("node_modules") {
        let mut opts = options();
        if js_rules {
            opts.eslint_suppression_rules = Some(vec![]);
        }
        let result = oxc_react_compiler::lint(&parsed.program, &semantic, &allocator, opts);
        for entry in result.diagnostics {
            report(&mut out, entry.category as usize, entry.diagnostic);
        }
    }
    if !js_rules && config["rules"].is_object() {
        let Ok(settings) = serde_json::from_value(config["settings"].clone()) else {
            return String::new();
        };
        let ctx = LintContext {
            semantic,
            record: parsed.module_record,
            path: path.into(),
            settings,
            diagnostics: RefCell::default(),
            out: RefCell::new(out),
        };
        if syntax_rules(&ctx, &config["rules"]).is_none() {
            return String::new();
        }
        out = ctx.out.into_inner();
    }
    out.push(']');
    out
}

fn report(out: &mut String, category: usize, d: OxcDiagnostic) {
    if out.len() > 1 {
        out.push(',');
    }
    let primary = d.labels.iter().position(|l| l.primary()).unwrap_or(0);
    write!(out, "[{category},{primary},").unwrap();
    JSONReportHandler::new().render_report(out, &d).unwrap();
    out.push(']');
}

// The byte slices are borrowed for this call. The caller releases the
// returned string with vu_react_free, including an empty error response.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vu_react_lint(
    source: *const u8,
    len: usize,
    path: *const u8,
    path_len: usize,
    config: *const u8,
    config_len: usize,
    js_rules: bool,
) -> *mut c_char {
    let source = unsafe { slice::from_raw_parts(source, len) };
    let path = unsafe { slice::from_raw_parts(path, path_len) };
    let config = unsafe { slice::from_raw_parts(config, config_len) };
    let result = match (
        str::from_utf8(source),
        str::from_utf8(path),
        str::from_utf8(config),
    ) {
        (Ok(source), Ok(path), Ok(config)) => lint(source, path, config, js_rules),
        _ => String::new(),
    };
    CString::new(result).unwrap().into_raw()
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn vu_react_free(result: *mut c_char) {
    drop(unsafe { CString::from_raw(result) });
}
