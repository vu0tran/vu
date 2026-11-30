// Twin of fw.vu: Floyd-Warshall, d[i][j] = min(d[i][j], d[i][k] + d[k][j]), written as idiomatic Rust (Vec<Vec<f64>>, checked indexing).
use std::time::Instant;
fn fw(d: &mut [Vec<f64>], n: usize) {
    for k in 0..n {
        for i in 0..n {
            for j in 0..n {
                d[i][j] = d[i][j].min(d[i][k] + d[k][j]);
            }
        }
    }
}

fn mat(n: usize, seed: i64) -> Vec<Vec<f64>> {
    let mut m = Vec::new();
    let mut x = seed;
    for _ in 0..n {
        let mut row = Vec::new();
        for _ in 0..n {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            row.push((((x >> 33) % 1000 + 1000) % 1000) as f64 / 7.0);
        }
        m.push(row);
    }
    m
}

fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, reps) = (env("N", 500), env("REPS", 1));
    let mut d = mat(n, 1);
    let t0 = Instant::now();
    for _ in 0..reps {
        fw(&mut d, n);
    }
    eprintln!("loop {:.3} s", t0.elapsed().as_secs_f64());
    let mut s = 0.0;
    for i in 0..n {
        for j in 0..n {
            s += d[i][j] * ((i * 31 + j) % 17) as f64;
        }
    }
    println!("{:.10}", s);
}
