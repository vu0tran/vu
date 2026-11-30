// FNV-1a as the fnv crate (1.0.7) defines it, for bench/strmap's Rust twins where ~/.cargo has no fnv
// (CI runners): bench/tune/compare.py builds it as the crate `fnv`. Nothing is downloaded.
use std::hash::{BuildHasherDefault, Hasher};
pub struct FnvHasher(u64);
impl Default for FnvHasher {
    fn default() -> FnvHasher { FnvHasher(0xcbf29ce484222325) }
}
impl Hasher for FnvHasher {
    fn finish(&self) -> u64 { self.0 }
    fn write(&mut self, bytes: &[u8]) {
        let mut h = self.0;
        for b in bytes { h ^= *b as u64; h = h.wrapping_mul(0x100000001b3); }
        self.0 = h;
    }
}
pub type FnvBuildHasher = BuildHasherDefault<FnvHasher>;
