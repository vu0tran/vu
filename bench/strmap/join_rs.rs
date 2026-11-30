// Twin of join.vu: a HashMap<String, usize> from key to build row, probed by the probe side's keys.
include!("common_rs.rs");
use std::collections::HashMap;
use std::hash::BuildHasher;
use std::time::Instant;
fn join<S: BuildHasher>(rows: &HashMap<String, usize, S>, amount: &[i64], keys: &[String], qty: &[i64]) -> i64 {
    let mut s: i64 = 0;
    for (i, k) in keys.iter().enumerate() {
        if let Some(&r) = rows.get(k) { s = s.checked_add(amount[r].checked_mul(qty[i]).unwrap()).unwrap(); }
    }
    s
}
fn run<S: BuildHasher + Default>() {
    let n = env("N", 1000000);
    let p = env("P", 4000000);
    let mut rows: HashMap<String, usize, S> = HashMap::default();
    let mut amount: Vec<i64> = Vec::new();
    let mut x: i64 = 777;
    for _ in 0..n {
        x = lcg(x);
        let id = ((x >> 33) & 0x3fffffff) % (2 * n);
        let k = format!("c{}", id);
        if rows.contains_key(&k) { continue; }
        rows.insert(k, amount.len());
        amount.push(id % 1000 + 1);
    }
    let mut keys: Vec<String> = Vec::new();
    let mut qty: Vec<i64> = Vec::new();
    let mut y: i64 = 4242;
    for i in 0..p {
        y = lcg(y);
        keys.push(format!("c{}", ((y >> 33) & 0x3fffffff) % (2 * n)));
        qty.push(i % 7 + 1);
    }
    let t0 = Instant::now();
    let s = join(&rows, &amount, &keys, &qty);
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    println!("{} {}", rows.len(), s);
}
fn main() { if fast() { run::<FastBuild>() } else { run::<std::collections::hash_map::RandomState>() } }
