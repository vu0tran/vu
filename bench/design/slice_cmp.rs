// Idiomatic Rust: &s[a..b] is a view; == and find on it.
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(10000000);
    let rows: Vec<String> = (0..1000).map(|i| format!("id{:04}|name{}|tag{}", i % 7, i, i % 13)).collect();
    let mut hits = 0;
    for i in 0..n {
        let r = &rows[i % 1000];
        if &r[0..6] == "id0003" { hits += 1; }
        if r[7..].find("tag1").is_some() { hits += 1; }
    }
    println!("{}", hits);
}
