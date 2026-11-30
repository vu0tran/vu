// Outliers: the readings more than K standard deviations from the mean (twin of outlier.vu).
fn mean(xs: &[f64]) -> f64 {
    let mut s = 0.0;
    for x in xs {
        s += x;
    }
    s / xs.len() as f64
}

fn stdev(xs: &[f64]) -> f64 {
    let m = mean(xs);
    let mut s = 0.0;
    for x in xs {
        s += (x - m) * (x - m);
    }
    (s / xs.len() as f64).sqrt()
}

fn main() {
    let n: i64 = std::env::var("N").ok().and_then(|s| s.parse().ok()).unwrap_or(20000);
    let mut xs: Vec<f64> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..n {
        x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let mut v = ((x >> 33) % 1000) as f64 / 10.0;
        if (x >> 20) % 97 == 0 {
            v *= 4.0;
        }
        xs.push(v);
    }
    let mut out: Vec<usize> = Vec::new();
    for i in 0..xs.len() {
        if (xs[i] - mean(&xs)).abs() > 2.0 * stdev(&xs) {
            out.push(i);
        }
    }
    let mut h: i64 = 0;
    for &i in &out {
        h = (h * 31 + i as i64) % 1000000007;
    }
    println!("{} {}", out.len(), h);
}
