// Twin of rdf.vu: a HashMap<i64, i64> of N LCG keys (default 16M), then Q lookups (default 3N) from
// a list (half hits), the values found summed. FAST=0 in the environment uses std's default SipHash;
// otherwise a one-multiply hasher (Fibonacci, like Vu's vu_hash_int_fast), std only. The idiomatic
// loop: an iterator sum, in order (Rust has no way to say the order doesn't matter).
use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};
use std::time::Instant;
#[derive(Default)]
struct Fib(u64);
impl Hasher for Fib {
    fn finish(&self) -> u64 { self.0 }
    fn write(&mut self, _: &[u8]) { unimplemented!() }
    fn write_i64(&mut self, v: i64) { self.0 = (v as u64 ^ 0x5bd1e9955bd1e995).wrapping_mul(0x9E3779B97F4A7C15); }
}
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn env(name: &str, d: i64) -> i64 { std::env::var(name).ok().and_then(|s| s.parse().ok()).unwrap_or(d) }
fn run<S: std::hash::BuildHasher + Default>() {
    let n = env("N", 16000000);
    let q = env("Q", 3 * n);
    let mut m: HashMap<i64, f64, S> = HashMap::default();
    let (mut x, mut y) = (12345i64, 12345i64);
    for i in 0..n { x = lcg(x); m.insert(x >> 20, i as f64 * 0.001); }
    let mut keys: Vec<i64> = Vec::new();
    for i in 0..q {
        if i % 2 == 0 { y = lcg(y); keys.push(y >> 20); } else { x = lcg(x); keys.push(x >> 20); }
    }
    let t0 = Instant::now();
    let s: f64 = keys.iter().map(|k| *m.get(k).unwrap_or(&0.0)).sum();
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    println!("{:.17}", s);
}
fn main() {
    if std::env::var("FAST").map(|v| v == "0").unwrap_or(false) { run::<std::collections::hash_map::RandomState>() } else { run::<BuildHasherDefault<Fib>>() }
}
