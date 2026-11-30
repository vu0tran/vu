// Twin of hist.vu: the same values in a Vec<i64>, counted into a Vec<i64> of 256, as idiomatic Rust.
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, reps) = (env("N", 16000000), env("REPS", 10));
    let mut data: Vec<i64> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..n {
        x = lcg(x);
        data.push(((x as u64) >> 33) as i64 & 255);
    }
    let t0 = Instant::now();
    let mut counts = vec![0i64; 256];
    for _ in 0..reps {
        for &v in &data { counts[v as usize] += 1; }
    }
    eprintln!("count loops {:.3} s", t0.elapsed().as_secs_f64());
    let check: i64 = counts.iter().enumerate().map(|(i, &c)| c * (i as i64 + 1)).sum();
    println!("{} {} {}", counts[0], counts[255], check);
}
