// Idiomatic Rust: each line's fields collected into a Vec<&str> and handed to a function.
fn row(f: &[&str]) -> i64 { f[1].parse::<i64>().unwrap_or(0) + f[3].parse::<i64>().unwrap_or(0) + f[2].len() as i64 * 1000000000000 }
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
        let f: Vec<&str> = line.split(',').collect();
        let r = row(&f);
        total += r % 1000000000000;
        longest = longest.max(r / 1000000000000);
    }
    }
    println!("{} {}", total, longest);
}
