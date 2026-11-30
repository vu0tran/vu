// Twin of dict.vu: HashMap<String, i64>, std's default hasher (SipHash 1-3), or FNV-1a with FAST=1.
include!("common_rs.rs");
use std::collections::HashMap;
use std::hash::BuildHasher;
use std::time::Instant;
fn lookups<S: BuildHasher>(m: &HashMap<String, i64, S>, ps: &[String]) -> i64 {
    let mut s: i64 = 0;
    for k in ps { s = s.checked_add(*m.get(k).unwrap_or(&0)).unwrap(); }
    s
}
fn run<S: BuildHasher + Default>() {
    let n = env("N", 1000000);
    let q = env("Q", 8000000);
    let mut m: HashMap<String, i64, S> = HashMap::default();
    for i in 0..n { m.insert(format!("key{}", i), i); }
    let mut ps: Vec<String> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..q {
        x = lcg(x);
        ps.push(format!("key{}", ((x >> 33) & 0x3fffffff) % (2 * n)));
    }
    let t0 = Instant::now();
    let s = lookups(&m, &ps);
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    println!("{}", s);
}
fn main() { if fast() { run::<FastBuild>() } else { run::<std::collections::hash_map::RandomState>() } }
