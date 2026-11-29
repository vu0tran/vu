// The fastest Rust: a stack array per pass ([0i64; 8]).
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(10000000);
    let mut total = 0i64;
    for i in 0..n {
        let mut w = [0i64; 8];
        for k in 0..8 { w[k] = (i + k as i64) % 13; }
        let mut s = 0;
        for k in 0..8 { s += w[k] * w[7 - k]; }
        total += s % 7;
    }
    println!("{}", total);
}
