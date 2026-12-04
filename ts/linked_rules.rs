// The rules use Vu's resolved configuration and report into the same
// native diagnostic stream as the React compiler.
extern crate self as oxc_macros;
use oxc_diagnostics::OxcDiagnostic;
use oxc_semantic::{AstNode, Semantic};
use serde_json::Value;
use std::{
    cell::RefCell,
    path::{Path, PathBuf},
};

#[path = "../../oxc_linter/src/globals.rs"]
mod globals;
#[path = "../../oxc_linter/src/config/settings/react.rs"]
mod react_settings;
mod nextjs {
    include!("nextjs.inc");
}
#[path = "../../oxc_linter/src/utils/comment.rs"]
mod comment;
#[path = "../../oxc_linter/src/config/settings/jsx_a11y.rs"]
mod jsx_settings;
#[path = "../../oxc_linter/src/utils/url.rs"]
mod url;
mod utils {
    pub use crate::comment::count_comment_lines;
    pub use crate::{nextjs::*, url::*};
    include!("helpers.inc");
}
mod ast_util {
    use oxc_allocator::GetAddress;
    use oxc_ast::AstKind;
    use oxc_ast::ast::BindingIdentifier;
    use oxc_semantic::{AstNodes, NodeId};
    include!("ast.inc");
    use super::*;
    pub fn get_declaration_of_variable<'a, 'b>(
        id: &oxc_ast::ast::IdentifierReference<'a>,
        model: &'b LintContext<'a>,
    ) -> Option<&'b AstNode<'a>> {
        let scope = model.semantic.scoping();
        let sym = scope.get_reference(id.reference_id()).symbol_id()?;
        Some(model.nodes().get_node(scope.symbol_declaration(sym)))
    }
}
#[derive(Default, serde::Deserialize)]
struct Settings {
    #[serde(default, rename = "jsx-a11y")]
    jsx_a11y: jsx_settings::JSXA11yPluginSettings,
    #[serde(default)]
    react: react_settings::ReactPluginSettings,
}
struct LintContext<'a> {
    semantic: Semantic<'a>,
    record: oxc_syntax::module_record::ModuleRecord<'a>,
    path: PathBuf,
    settings: Settings,
    diagnostics: RefCell<Vec<OxcDiagnostic>>,
    out: RefCell<String>,
}
mod context {
    pub(crate) use crate::LintContext;
    pub(crate) type ContextHost<'a> = LintContext<'a>;
}
use context::ContextHost;
impl<'a> std::ops::Deref for LintContext<'a> {
    type Target = Semantic<'a>;
    fn deref(&self) -> &Semantic<'a> {
        &self.semantic
    }
}
impl<'a> LintContext<'a> {
    fn find_prev_token_within(&self, start: u32, end: u32, token: &str) -> Option<u32> {
        self.source_text()[start as usize..end as usize]
            .rmatch_indices(token)
            .map(|(i, _)| i as u32)
            .find(|i| {
                !self
                    .semantic
                    .comments()
                    .iter()
                    .any(|c| c.span.start <= start + i && start + i < c.span.end)
            })
    }
    fn semantic(&self) -> &Semantic<'a> {
        &self.semantic
    }
    fn scoping(&self) -> &oxc_semantic::Scoping {
        self.semantic.scoping()
    }
    fn source_text(&self) -> &str {
        self.semantic.source_text()
    }
    fn nodes(&self) -> &oxc_semantic::AstNodes<'a> {
        self.semantic.nodes()
    }
    fn module_record(&self) -> &oxc_syntax::module_record::ModuleRecord<'a> {
        &self.record
    }
    fn file_path(&self) -> &Path {
        &self.path
    }
    fn source_type(&self) -> SourceType {
        *self.semantic.source_type()
    }
    fn settings(&self) -> &Settings {
        &self.settings
    }
    fn diagnostic(&self, d: OxcDiagnostic) {
        self.diagnostics.borrow_mut().push(d);
    }

    // The unknown-property rule offers a suggestion, never an automatic fix.
    fn diagnostic_with_suggestion(&self, d: OxcDiagnostic, _: impl FnOnce(Suggestion)) {
        self.diagnostic(d);
    }
}
struct Suggestion;
impl Suggestion {
    fn replace(&self, _: oxc_span::Span, _: &str) {}
}
mod rule {
    use super::*;
    pub(crate) trait Rule: Default {
        fn from_configuration(_: Value) -> Result<Self, serde_json::Error> {
            Ok(Self::default())
        }
        fn should_run(&self, _: &LintContext) -> bool {
            true
        }
        fn run_once(&self, _: &LintContext) {}
        fn run<'a>(&self, _: &AstNode<'a>, _: &LintContext<'a>) {}
    }
    pub(crate) struct DefaultRuleConfig<T>(T);
    impl<T: Default + serde::de::DeserializeOwned> DefaultRuleConfig<T> {
        pub fn from_value(value: Value) -> Result<Self, serde_json::Error> {
            match value.get(0) {
                Some(v) => serde_json::from_value(v.clone()).map(Self),
                None => Ok(Self(T::default())),
            }
        }
        pub fn into_inner(self) -> T {
            self.0
        }
    }
}
fn check<R: rule::Rule>(ctx: &LintContext, config: &Value, index: usize) -> Option<()> {
    let Some(options) = config.get(index.to_string()) else {
        return Some(());
    };
    let rule = R::from_configuration(options.clone()).ok()?;
    if rule.should_run(ctx) {
        rule.run_once(ctx);
        for node in ctx.nodes().iter() {
            rule.run(node, ctx);
        }
        for d in ctx.diagnostics.borrow_mut().drain(..) {
            report(&mut ctx.out.borrow_mut(), 24 + index, d);
        }
    }
    Some(())
}
include!("registry.inc");
