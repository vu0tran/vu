// matrix-vector products, the twin of mv.vu: y = A x with zip/map/sum per row
fn mv(a: &[f64], x: &[f64], y: &mut [f64]) {
    let n = x.len();
    for r in 0..n {
        y[r] = a[r * n..(r + 1) * n].iter().zip(x.iter()).map(|(p, q)| p * q).sum::<f64>();
    }
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    let n: usize = args[1].parse().unwrap();
    let reps: usize = args[2].parse().unwrap();
    let a: Vec<f64> = (0..n * n).map(|i| 1.0 / ((i % 1000 + 1) as f64) - 0.0005).collect();
    let mut x = vec![1.0; n];
    let mut y = vec![0.0; n];
    for _ in 0..reps {
        mv(&a, &x, &mut y);
        let mut m: f64 = 0.0;
        for v in &y { m = m.max(v.abs()); }
        for i in 0..n { x[i] = y[i] / m; }
    }
    println!("{:.12} {:.12}", x[0], x[n - 1]);
}
