// Twin of wc.vu: HashMap<String, i64> counting words (entry API on a borrowed key would need a
// String per word anyway: get_mut first, insert a copy when missing, as idiomatic code does).
include!("common_rs.rs");
use std::collections::HashMap;
use std::hash::BuildHasher;
use std::time::Instant;
fn count<S: BuildHasher + Default>(ws: &[String]) -> HashMap<String, i64, S> {
    let mut c: HashMap<String, i64, S> = HashMap::default();
    for w in ws {
        if let Some(v) = c.get_mut(w.as_str()) { *v += 1; } else { c.insert(w.clone(), 1); }
    }
    c
}
fn run<S: BuildHasher + Default>() {
    let d = env("D", 1000000);
    let w = env("W", 2 * d);
    let mut ws: Vec<String> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..w {
        x = lcg(x);
        ws.push(format!("w{}", ((x >> 33) & 0x3fffffff) % d));
    }
    let t0 = Instant::now();
    let c = count::<S>(&ws);
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    let mut sq: i64 = 0;
    for (_, v) in &c { sq += v * v; }
    println!("{} {}", c.len(), sq);
}
fn main() { if fast() { run::<FastBuild>() } else { run::<std::collections::hash_map::RandomState>() } }
