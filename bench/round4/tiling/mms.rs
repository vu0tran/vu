// Twin of mms.vu: naive matrix multiply with the sum in a variable (i, j, k), written as idiomatic Rust (Vec<Vec<f64>>, checked indexing).
use std::time::Instant;
fn matmul(a: &[Vec<f64>], b: &[Vec<f64>], c: &mut [Vec<f64>], n: usize) {
    for i in 0..n {
        for j in 0..n {
            let mut s = 0.0;
            for k in 0..n {
                s += a[i][k] * b[k][j];
            }
            c[i][j] = s;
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
    let (n, reps) = (env("N", 1024), env("REPS", 1));
    let a = mat(n, 1);
    let b = mat(n, 2);
    let mut c = mat(n, 3);
    let t0 = Instant::now();
    for _ in 0..reps {
        matmul(&a, &b, &mut c, n);
    }
    eprintln!("loop {:.3} s", t0.elapsed().as_secs_f64());
    let mut s = 0.0;
    for i in 0..n {
        for j in 0..n {
            s += c[i][j] * ((i * 31 + j) % 17) as f64;
        }
    }
    println!("{:.10}", s);
}
