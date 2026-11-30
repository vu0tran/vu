// A key built per pass by format!, looked up in a map and dropped.
use std::collections::HashMap;

fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).map(|s| s.parse().unwrap()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 2000000);
    let mut m: HashMap<String, i64> = HashMap::new();
    for i in 0..1000 {
        m.insert(format!("user{}:item{}", i, i % 7), i);
    }
    let mut hits = 0;
    let mut total: i64 = 0;
    for i in 0..n {
        let key = format!("user{}:item{}", i % 1500, i % 7);
        if let Some(v) = m.get(&key) {
            hits += 1;
            total += v;
        }
    }
    println!("{} {}", hits, total);
}
