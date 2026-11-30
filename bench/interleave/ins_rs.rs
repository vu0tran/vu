// Twin of ins.vu: the inserts of pf_map.rs's setup, timed alone (std HashMap, the one-multiply
// hasher pf_map.rs uses).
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
fn main() {
    let n: i64 = std::env::var("N").ok().and_then(|s| s.parse().ok()).unwrap_or(16000000);
    let mut x = 12345i64;
    let t0 = Instant::now();
    let mut m: HashMap<i64, i64, BuildHasherDefault<Fib>> = HashMap::default();
    for i in 0..n { x = lcg(x); m.insert(x >> 20, i); }
    let t1 = Instant::now();
    let mut keys: Vec<i64> = Vec::new();
    for _ in 0..n { x = lcg(x); keys.push(x >> 20); }
    let t2 = Instant::now();
    eprintln!("lookup loop {:.3} s (inserts); list {:.3} s", (t1 - t0).as_secs_f64(), (t2 - t1).as_secs_f64());
    println!("{} {}", m.len(), keys.len());
}
