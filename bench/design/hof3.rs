// Idiomatic Rust: the same generic reduction with closures (monomorphized, unchecked).
fn sum_by<T: Copy>(xs: &[T], f: impl Fn(T) -> i64) -> i64 {
    let mut s = 0;
    for &x in xs { s += f(x); }
    s
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let reps: usize = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(200);
    let mut xs: Vec<i64> = Vec::new();
    let mut seed: u64 = 7;
    for _ in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        xs.push((seed >> 20) as i64);
    }
    let mut t: i64 = 0;
    for _ in 0..reps {
        t += sum_by(&xs, |x| x % 1000);
        t += sum_by(&xs, |x| x & 255);
        t = t % 1000000007;
    }
    println!("{}", t);
}
