// Twin of graph.vu: the same graph in two Vec<usize> (offsets and targets), distances in a Vec<i64>,
// the queue a Vec<usize> with a head and a tail, as idiomatic Rust.
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, d, srcs) = (env("N", 4000000), env("D", 8), env("S", 4));
    let mut off: Vec<usize> = vec![0];
    let mut tgt: Vec<usize> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..n {
        x = lcg(x);
        let deg = ((x as u64) >> 33) as usize % (2 * d + 1);
        for _ in 0..deg {
            x = lcg(x);
            tgt.push(((x as u64) >> 33) as usize % n);
        }
        off.push(tgt.len());
    }
    let t0 = Instant::now();
    let mut dist: Vec<i64> = vec![-1; n];
    let mut q: Vec<usize> = vec![0; n];
    let mut check: i64 = 0;
    for s in 0..srcs {
        dist.fill(-1);
        let start = (s * 7919) % n;
        dist[start] = 0;
        q[0] = start;
        let (mut head, mut tail) = (0, 1);
        while head < tail {
            let v = q[head];
            head += 1;
            let dv = dist[v] + 1;
            for &w in &tgt[off[v]..off[v + 1]] {
                if dist[w] < 0 {
                    dist[w] = dv;
                    q[tail] = w;
                    tail += 1;
                }
            }
        }
        let far = *dist.iter().max().unwrap();
        let sum: i64 = dist.iter().filter(|&&v| v > 0).sum();
        check += tail as i64 * 1000003 + sum * 101 + far;
    }
    eprintln!("searches {:.3} s", t0.elapsed().as_secs_f64());
    println!("{} {}", tgt.len(), check);
}
