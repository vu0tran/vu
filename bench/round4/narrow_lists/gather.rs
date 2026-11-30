// Twin of gather.vu (bench/gather/g1_rs.rs): an iterator over the indices, a checked index into xs.
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn total(xs: &[i64], idx: &[usize]) -> i64 { idx.iter().fold(0i64, |s, &j| s.wrapping_add(xs[j])) }
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, reps) = (env("N", 16000000), env("REPS", 3));
    let mut xs: Vec<i64> = Vec::new();
    let mut idx: Vec<usize> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..n {
        x = lcg(x);
        xs.push(x >> 7);
        idx.push((((x >> 33) % n as i64 + n as i64) % n as i64) as usize);
    }
    let t0 = Instant::now();
    let mut s: i64 = 0;
    for _ in 0..reps { s = s.wrapping_add(total(&xs, &idx)); }
    eprintln!("lookup loops {:.3} s", t0.elapsed().as_secs_f64());
    println!("{}", s);
}
