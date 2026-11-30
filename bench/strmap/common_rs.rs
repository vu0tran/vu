// Shared by the Rust twins (included with include!): the LCG, the env numbers, and the fast hasher:
// FNV-1a from the fnv crate (1.0.7, the one in ~/.cargo; FxHash isn't there, and nothing is
// downloaded). build.sh compiles it with rustc.
pub fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
pub fn env(name: &str, d: i64) -> i64 { std::env::var(name).ok().and_then(|s| s.parse().ok()).unwrap_or(d) }
pub type FastBuild = fnv::FnvBuildHasher;
pub fn fast() -> bool { std::env::var("FAST").map(|s| s != "0").unwrap_or(false) }
