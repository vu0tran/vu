// Twin of sum.vu: the same list, the same scans, written as idiomatic Rust (Vec<i64>, iterators).
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, reps) = (env("N", 16000000), env("REPS", 20));
    let mut xs: Vec<i64> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..n {
        x = lcg(x);
        xs.push(((x as u64) >> 33) as i64 % 1000);
    }
    let t0 = Instant::now();
    let mut s: i64 = 0;
    let mut small: i64 = 0;
    for _ in 0..reps {
        s += xs.iter().sum::<i64>();
        small += xs.iter().filter(|&&v| v < 100).count() as i64;
    }
    eprintln!("scan loops {:.3} s", t0.elapsed().as_secs_f64());
    println!("{} {}", s, small);
}
