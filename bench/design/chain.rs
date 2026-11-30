// (bench/interleave/chain_rs.rs: the twin of chain.vu)
// Twin of chain.vu: the same lists (Vec<i64>), the same walks and finds, written as Rust loops.
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn sh(x: i64) -> i64 { ((x as u64) >> 33) as i64 }
fn walk(next: &[i64], start: i64, steps: i64) -> i64 {
    let mut c = start;
    for _ in 0..steps { c = next[c as usize]; }
    c
}
fn find(parent: &[i64], x: i64) -> i64 {
    let mut r = x;
    while parent[r as usize] != r { r = parent[r as usize]; }
    r
}
fn main() {
    let env = |k: &str, d: i64| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, q, steps) = (env("N", 16000000), env("Q", 2000000), env("STEPS", 8));
    let mut perm: Vec<i64> = (0..n).collect();
    let mut x: i64 = 77;
    let mut i = n - 1;
    while i > 0 {
        x = lcg(x);
        let j = sh(x) % (i + 1);
        perm.swap(i as usize, j as usize);
        i -= 1;
    }
    let mut next = vec![0i64; n as usize];
    for k in 0..n as usize { next[perm[k] as usize] = perm[(k + 1) % n as usize]; }
    let mut parent = vec![0i64; n as usize];
    for k in 1..n {
        x = lcg(x);
        parent[k as usize] = if k % 1000 == 0 { k } else { sh(x) % k };
    }
    let mut starts: Vec<i64> = Vec::with_capacity(q as usize);
    for _ in 0..q { x = lcg(x); starts.push(sh(x) % n); }
    let t0 = Instant::now();
    let mut a: i64 = 0;
    for &s in &starts { a = a.checked_add(walk(&next, s, steps)).unwrap(); }
    let t1 = Instant::now();
    let mut b: i64 = 0;
    for &s in &starts { b = b.checked_add(find(&parent, s)).unwrap(); }
    let t2 = Instant::now();
    eprintln!("lookup loop {:.3} s (walk {:.3}, find {:.3})", (t2 - t0).as_secs_f64(), (t1 - t0).as_secs_f64(), (t2 - t1).as_secs_f64());
    println!("{} {}", a, b);
}
