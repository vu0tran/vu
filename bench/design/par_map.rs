// Threaded Rust: the same map over OMP_NUM_THREADS scoped threads, one chunk each.
fn step(a: &[f64], b: &[f64], c: &[f64], out: &mut [f64], threads: usize) {
    let chunk = (out.len() + threads - 1) / threads;
    std::thread::scope(|s| {
        for (k, part) in out.chunks_mut(chunk.max(1)).enumerate() {
            let base = k * chunk;
            s.spawn(move || {
                for (j, o) in part.iter_mut().enumerate() {
                    let i = base + j;
                    *o = a[i] * b[i] + c[i] * 0.5;
                }
            });
        }
    });
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let n: usize = args.get(1).map(|s| s.parse().unwrap()).unwrap_or(4000000);
    let reps: usize = args.get(2).map(|s| s.parse().unwrap()).unwrap_or(50);
    let threads: usize = std::env::var("OMP_NUM_THREADS").ok().and_then(|s| s.parse().ok()).unwrap_or(1);
    let a: Vec<f64> = (0..n).map(|i| (i % 1000) as f64 * 0.001).collect();
    let b: Vec<f64> = (0..n).map(|i| 1.0 - (i % 7) as f64 * 0.1).collect();
    let c: Vec<f64> = (0..n).map(|i| (i % 13) as f64).collect();
    let mut out = vec![0.0; n];
    let mut t = 0.0;
    for r in 0..reps {
        step(&a, &b, &c, &mut out, threads);
        t += out[r * 997 % n];
    }
    println!("{:.6}", t);
}
