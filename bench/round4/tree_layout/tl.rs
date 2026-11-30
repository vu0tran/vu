// Twin of tl.vu: the same inserts into an unbalanced BST of Option<Box<Node>>, the same two search
// loops (each key from the result before; searches under a condition), written as a Rust programmer
// would (recursive insert and searches, which rustc turns into loops).
use std::time::Instant;
struct Node { key: i64, left: Option<Box<Node>>, right: Option<Box<Node>> }
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn insert(t: &mut Option<Box<Node>>, key: i64) {
    match t {
        Some(n) => if key < n.key { insert(&mut n.left, key) } else if key > n.key { insert(&mut n.right, key) },
        None => *t = Some(Box::new(Node { key, left: None, right: None })),
    }
}
fn floor_key(t: &Option<Box<Node>>, key: i64, best: i64) -> i64 {
    match t {
        Some(n) => if key < n.key { floor_key(&n.left, key, best) } else if key > n.key { floor_key(&n.right, key, n.key) } else { n.key },
        None => best,
    }
}
fn has(t: &Option<Box<Node>>, key: i64) -> bool {
    match t {
        Some(n) => if key < n.key { has(&n.left, key) } else if key > n.key { has(&n.right, key) } else { true },
        None => false,
    }
}
fn shr(x: i64, s: u32) -> i64 { ((x as u64) >> s) as i64 }
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, q) = (env("N", 4000000), env("Q", 2000000));
    let mut root: Option<Box<Node>> = None;
    let mut x: i64 = 12345;
    let mut keys: Vec<i64> = Vec::new();
    for _ in 0..n {
        x = lcg(x);
        keys.push(shr(x, 24));
        insert(&mut root, shr(x, 24));
    }
    let t0 = Instant::now();
    let mut y: i64 = 999;
    let mut acc: i64 = 0;
    for _ in 0..q {
        y = lcg(y.wrapping_add(acc));
        let f = floor_key(&root, shr(y, 24), -1);
        acc = (acc + f) % 1000000007;
    }
    let t1 = Instant::now();
    let mut hits = 0;
    for i in 0..q {
        y = lcg(y);
        let mut k = shr(y, 24);
        if i % 2 == 0 { k = keys[(shr(y, 33) as usize) % keys.len()]; }
        if i % 5 != 0 && has(&root, k) { hits += 1; }
    }
    let t2 = Instant::now();
    eprintln!("lookup loop {:.3} s (chain {:.3}, cond {:.3})", (t2 - t0).as_secs_f64(), (t1 - t0).as_secs_f64(), (t2 - t1).as_secs_f64());
    println!("acc {}, hits {} of {}, {} inserts", acc, hits, q, n);
    std::mem::forget(root);
}
