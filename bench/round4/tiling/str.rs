// Twin of str.vu: the same 5-point blur written row by row (for i, then j), written as idiomatic Rust (Vec<Vec<f64>>, checked indexing).
use std::time::Instant;
fn blur(a: &[Vec<f64>], b: &mut [Vec<f64>], n: usize) {
    for i in 1..n - 1 {
        for j in 1..n - 1 {
            b[i][j] = (a[i - 1][j] + a[i + 1][j] + a[i][j - 1] + a[i][j + 1] + a[i][j]) * 0.2;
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
            row.push(((x >> 33) % 1000) as f64 / 7.0);
        }
        m.push(row);
    }
    m
}

fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, reps) = (env("N", 2000), env("REPS", 10));
    let mut a = mat(n, 1);
    let mut b = mat(n, 2);
    let t0 = Instant::now();
    for _ in 0..reps {
        blur(&a, &mut b, n);
        blur(&b, &mut a, n);
    }
    eprintln!("loop {:.3} s", t0.elapsed().as_secs_f64());
    let mut s = 0.0;
    for i in 0..n {
        for j in 0..n {
            s += a[i][j] * ((i * 31 + j) % 17) as f64;
        }
    }
    println!("{:.10}", s);
}
