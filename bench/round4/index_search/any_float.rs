// Twin of any_float.vu: the same Floats and searches, written as idiomatic Rust (iter().any).
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn main() {
    let env = |k: &str, d: i64| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, q) = (env("N", 100000), env("Q", 100000));
    let mut x: i64 = 12345;
    let mut xs: Vec<f64> = Vec::new();
    for _ in 0..n {
        x = lcg(x);
        xs.push((((x as u64) >> 33) as i64 % (2 * n)) as f64 * 0.25);
    }
    let t0 = Instant::now();
    let mut hits = 0;
    for _ in 0..q {
        x = lcg(x);
        let key = (((x as u64) >> 33) as i64 % (2 * n)) as f64 * 0.25;
        if xs.iter().any(|&v| v == key) { hits += 1; }
    }
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    println!("{}", hits);
}
