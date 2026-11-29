// The fastest Rust with std we wrote: no Vec per line, the fields taken from the split iterator.
use std::fmt::Write;
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let mut text = String::new();
    let mut seed: u64 = 7;
    for i in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let a = (seed >> 33) % 100000;
        let b = (seed >> 20) % 1000;
        write!(text, "{},{},name{},{}\n", i, a, b, b * 3).unwrap();
    }
    let reps: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(1);
    let mut total: i64 = 0;
    let mut longest = 0;
    for _ in 0..reps {
    for line in text.split('\n') {
        if line.is_empty() { continue; }
        let mut it = line.split(',');
        it.next();
        let a = it.next().unwrap();
        let name = it.next().unwrap();
        let b = it.next().unwrap();
        total += a.parse::<i64>().unwrap_or(0) + b.parse::<i64>().unwrap_or(0);
        longest = longest.max(name.len());
    }
    }
    println!("{} {}", total, longest);
}
