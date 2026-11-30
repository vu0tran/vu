// Twin of g3.vu: the same random graph as a Vec<Vec<usize>>, the same breadth-first searches level
// by level (a Vec<bool> of seen vertices, the next frontier pushed), as idiomatic Rust.
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn bfs(adj: &[Vec<usize>], src: usize) -> i64 {
    let mut seen = vec![false; adj.len()];
    let mut frontier = vec![src];
    seen[src] = true;
    let (mut total, mut level) = (0i64, 0i64);
    while !frontier.is_empty() {
        let mut next = Vec::new();
        for &v in &frontier {
            for &w in &adj[v] {
                if !seen[w] {
                    seen[w] = true;
                    next.push(w);
                }
            }
        }
        level += 1;
        total += level * next.len() as i64 + next.len() as i64;
        frontier = next;
    }
    total
}
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, d, reps) = (env("N", 4000000), env("D", 8), env("REPS", 3));
    let mut adj: Vec<Vec<usize>> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..n {
        let mut es = Vec::new();
        for _ in 0..d {
            x = lcg(x);
            es.push((((x >> 33) % n as i64 + n as i64) % n as i64) as usize);
        }
        adj.push(es);
    }
    let t0 = Instant::now();
    let mut s: i64 = 0;
    for r in 0..reps { s += bfs(&adj, r * 7919 % n); }
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    println!("{}", s);
}
