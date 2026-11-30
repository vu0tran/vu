// red.rs with rayon's par_iter: the sums split across threads by work stealing (not a fixed order:
// the last bits can change from run to run and with the thread count)
use rayon::prelude::*;
use std::time::Instant;
#[inline(never)] fn sum(a: &[f64]) -> f64 { a.par_iter().sum::<f64>() }
#[inline(never)] fn dot(a: &[f64], b: &[f64]) -> f64 { a.par_iter().zip(b.par_iter()).map(|(p, q)| p * q).sum::<f64>() }
#[inline(never)] fn ssq(a: &[f64]) -> f64 { a.par_iter().map(|p| p * p).sum::<f64>() }
#[inline(never)] fn heavy(a: &[f64], b: &[f64]) -> f64 { a.par_iter().zip(b.par_iter()).map(|(p, q)| (p * p + 1.0).sqrt() / (1.0 + q * q)).sum::<f64>() }
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a[1].parse().unwrap();
    let reps: usize = a[2].parse().unwrap();
    let w = a[3].clone();
    let mut x: u64 = 88172645463325252;
    let mut va = vec![0.0f64; n];
    let mut vb = vec![0.0f64; n];
    for i in 0..n {
        x ^= x << 13; x ^= x >> 7; x ^= x << 17;
        va[i] = (x >> 11) as f64 / 9007199254740992.0 - 0.5;
        x ^= x << 13; x ^= x >> 7; x ^= x << 17;
        vb[i] = (x >> 11) as f64 / 9007199254740992.0 - 0.5;
    }
    let t = Instant::now();
    let mut acc = 0.0;
    for r in 0..reps {
        va[r % n] += 1e-9;
        acc += match w.as_str() { "sum" => sum(&va), "dot" => dot(&va, &vb), "ssq" => ssq(&va), _ => heavy(&va, &vb) };
    }
    eprintln!("{} rayon {:.4} s", w, t.elapsed().as_secs_f64());
    println!("{:.6} {:?}", acc, acc);
}
