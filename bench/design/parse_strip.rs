// Idiomatic Rust: trim() is a view, then parse.
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(5000000);
    let cells: Vec<String> = (0..1000).map(|i| format!("  {}  ", i * 7)).collect();
    let mut total: i64 = 0;
    for i in 0..n { total += cells[i % 1000].trim().parse::<i64>().unwrap_or(0); }
    println!("{}", total);
}
