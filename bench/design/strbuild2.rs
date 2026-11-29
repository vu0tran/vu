// Idiomatic fast Rust: write! straight into the String (no temporary).
use std::fmt::Write;
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(2000000);
    let names: Vec<String> = (0..100).map(|i| format!("item{}", i)).collect();
    let mut out = String::new();
    for i in 0..n {
        let name = &names[i % 100];
        write!(out, "{},{};{}\n", name, i, i * 7 % 1000).unwrap();
    }
    println!("{} {}", out.len(), &out[out.len() - 9..out.len() - 1]);
}
