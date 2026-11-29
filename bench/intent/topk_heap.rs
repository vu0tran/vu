// topk with a BinaryHeap of the 100 largest so far (Reverse: smallest on top), what a careful Rust
// programmer writes.
use std::cmp::Reverse;
use std::collections::BinaryHeap;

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
    let mode: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(2);
    let mut rows: Vec<Row> = Vec::new();
    let mut seed: u64 = 42;
    for _ in 0..n {
        let r = next(&mut seed);
        rows.push(Row { key: keyof(r, mode), val: (r >> 24) % 1000 });
    }
    let mut h: BinaryHeap<Reverse<(i64, usize)>> = BinaryHeap::new();
    for (i, r) in rows.iter().enumerate() {
        if h.len() < 100 {
            h.push(Reverse((r.key, i)));
        } else if r.key > h.peek().unwrap().0 .0 {
            h.pop();
            h.push(Reverse((r.key, i)));
        }
    }
    let mut top: Vec<i64> = h.into_iter().map(|Reverse((k, _))| k).collect();
    top.sort_unstable_by(|a, b| b.cmp(a));
    let mut chk: i64 = 0;
    for &k in &top { chk = chk.wrapping_mul(31).wrapping_add(k); }
    println!("top {}: last {}, checksum {}", top.len(), top[top.len() - 1], chk);
    std::hint::black_box(rows[0].val);
}
