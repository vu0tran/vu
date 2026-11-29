// groupsum, idiomatic Rust: a HashMap (std, SipHash) and entry().or_insert.
use std::collections::HashMap;

#[derive(Clone, Copy)]
struct Row { key: i64, val: i64 }

fn next(s: &mut u64) -> i64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    (*s >> 16) as i64
}

fn keyof(r: i64, mode: i64) -> i64 {
    match mode {
        0 => r % 1000,
        1 => r % 2000000,
        _ => (((r % 2000000) as u64).wrapping_mul(0x9E3779B97F4A7C15) >> 20) as i64,
    }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(10000000);
    let mode: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(0);
    let mut rows: Vec<Row> = Vec::new();
    let mut seed: u64 = 42;
    for _ in 0..n {
        let r = next(&mut seed);
        rows.push(Row { key: keyof(r, mode), val: (r >> 24) % 1000 });
    }
    let mut sums: HashMap<i64, i64> = HashMap::new();
    for row in &rows {
        *sums.entry(row.key).or_insert(0) += row.val;
    }
    let mut chk: i64 = 0;
    for (&k, &s) in &sums {
        chk = chk.wrapping_add(k.wrapping_mul(1000003).wrapping_add(s).wrapping_mul(s.wrapping_mul(2).wrapping_add(1)));
    }
    println!("{} groups, checksum {}", sums.len(), chk);
}
