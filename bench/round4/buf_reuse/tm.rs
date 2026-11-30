// A scratch map per pass: filled, counted, dropped.
use std::collections::HashMap;

fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).map(|s| s.parse().unwrap()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 100000);
    let mut total: i64 = 0;
    for i in 0..n {
        let mut m: HashMap<i64, i64> = HashMap::new();
        for j in 0..50 {
            m.insert((i * j) % 37, j);
        }
        total += m.len() as i64;
    }
    println!("{}", total);
}
