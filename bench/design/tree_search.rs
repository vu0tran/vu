// (bench/interleave/bst_tree_rs.rs: the twin of tree_search.vu)
// Twin of bst.vu: the same keys, the same tree (Option<Box<Node>>, each subtree's root a random one
// of its keys, children made before their parent as Vu's Node(...) does), the same lookups, and the
// search written the same way (recursive, which rustc turns into a loop).
use std::time::Instant;
struct Node { key: i64, left: Option<Box<Node>>, right: Option<Box<Node>> }
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn has(t: &Option<Box<Node>>, key: i64) -> bool {
    match t {
        Some(n) => if key < n.key { has(&n.left, key) } else if key > n.key { has(&n.right, key) } else { true },
        None => false,
    }
}
fn key_or(t: &Option<Box<Node>>, key: i64) -> i64 {
    match t {
        Some(n) => if key < n.key { key_or(&n.left, key) } else if key > n.key { key_or(&n.right, key) } else { n.key },
        None => -1,
    }
}
fn build(ks: &[i64], lo: usize, hi: usize, seed: &mut i64) -> Option<Box<Node>> {
    if lo >= hi { return None; }
    *seed = lcg(*seed);
    let m = lo + ((*seed as u64) >> 33) as usize % (hi - lo);
    let l = build(ks, lo, m, seed);
    let r = build(ks, m + 1, hi, seed);
    Some(Box::new(Node { key: ks[m], left: l, right: r }))
}
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, q) = (env("N", 10000000), env("Q", 2000000));
    let mut x: i64 = 12345;
    let mut raw: Vec<i64> = Vec::with_capacity(n);
    for _ in 0..n { x = lcg(x); raw.push(((x as u64) >> 24) as i64); }
    raw.sort();
    raw.dedup();
    let ks = raw;
    let mut seed: i64 = 777;
    let root = build(&ks, 0, ks.len(), &mut seed);
    let mut qs: Vec<i64> = Vec::with_capacity(q);
    let mut y: i64 = 999;
    for i in 0..q {
        y = lcg(y);
        if i % 2 == 0 { qs.push(ks[((y as u64) >> 33) as usize % ks.len()]); } else { qs.push(((y as u64) >> 24) as i64); }
    }
    let t0 = Instant::now();
    let mut hits = 0;
    for &k in &qs { if has(&root, k) { hits += 1; } }
    let t1 = Instant::now();
    let mut found: Vec<i64> = Vec::new();
    let mut misses = 0;
    for &k in &qs {
        found.push(key_or(&root, k));
        if *found.last().unwrap() < 0 { misses += 1; }
    }
    let t2 = Instant::now();
    let mut fh: i64 = 0;
    for &v in &found { fh = (fh * 31 + v + 7) % 1000000007; }
    eprintln!("lookup loop {:.3} s (count {:.3}, push {:.3})", (t2 - t0).as_secs_f64(), (t1 - t0).as_secs_f64(), (t2 - t1).as_secs_f64());
    println!("hits {} of {}, {} keys; {} misses, {}", hits, q, ks.len(), misses, fh);
    std::mem::forget(root);
}
