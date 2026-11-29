// Idiomatic Rust: generic higher-order functions taking closures (monomorphized per closure).
fn count_if<T: Copy>(xs: &[T], p: impl Fn(T) -> bool) -> i64 {
    let mut n = 0;
    for &x in xs { if p(x) { n += 1; } }
    n
}

fn fold<T: Copy>(xs: &[T], init: i64, f: impl Fn(i64, T) -> i64) -> i64 {
    let mut acc = init;
    for &x in xs { acc = f(acc, x); }
    acc
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let reps: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(100);
    let mut xs: Vec<i64> = Vec::new();
    let mut seed: u64 = 12345;
    for _ in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        xs.push(((seed >> 33) % 1000) as i64);
    }
    let mut total: i64 = 0;
    for r in 0..reps {
        let k = r % 7;
        total += count_if(&xs, |x| x % 7 == k);
        total += fold(&xs, 0, |a, x| a + (x ^ k)) % 1000;
    }
    println!("{}", total);
}
