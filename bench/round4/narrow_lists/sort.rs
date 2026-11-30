// Twin of sort.vu: a Vec<i64> sorted with sort_unstable (the faster of the standard library's sorts).
use std::time::Instant;
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let (n, reps) = (env("N", 8000000), env("REPS", 3));
    let mut check: i64 = 0;
    let mut secs = 0.0;
    for r in 0..reps {
        let mut xs: Vec<i64> = Vec::new();
        let mut x: i64 = 12345 + r as i64;
        for _ in 0..n {
            x = lcg(x);
            xs.push(((x as u64) >> 33) as i64);
        }
        let t0 = Instant::now();
        xs.sort_unstable();
        secs += t0.elapsed().as_secs_f64();
        for (i, &v) in xs.iter().enumerate() {
            if i % 1000 == 0 { check = check.wrapping_add(v.wrapping_mul(i as i64 + 1)); }
        }
    }
    eprintln!("sorts {:.3} s", secs);
    println!("{}", check);
}
