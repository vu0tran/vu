// Idiomatic Rust: a Vec of structs per pass.
#[derive(Clone, Copy)]
struct P { a: i64, b: i64 }
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(10000000);
    let mut total = 0i64;
    for i in 0..n {
        let mut w = vec![P { a: i % 13, b: i % 7 }; 8];
        for k in 0..8 { w[k].a = (i + k as i64) % 13; }
        let mut s = 0;
        for k in 0..8 { s += w[k].a * w[7 - k].b; }
        total += s % 7;
    }
    println!("{}", total);
}
