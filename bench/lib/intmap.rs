// intmap: a HashMap<i64, i64>: count N pseudo-random keys, look N others up, remove some, add
// more, and total what's left (in any order).
use std::collections::HashMap;

fn next(s: &mut u64) -> i64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    (*s >> 33) as i64
}

fn main() {
    let n: i64 = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(2000000);
    let mut seed: u64 = 7;
    let mut counts: HashMap<i64, i64> = HashMap::new();
    for _ in 0..n {
        let k = next(&mut seed) % (n / 2);
        *counts.entry(k).or_insert(0) += 1;
    }
    let mut hits = 0;
    for _ in 0..n {
        let k = next(&mut seed) % n;
        if let Some(c) = counts.get(&k) {
            hits += c;
        }
    }
    let mut removed = 0;
    for i in 0..n / 2 {
        if counts.get(&i).copied().unwrap_or(0) % 2 == 1 {
            counts.remove(&i);
            removed += 1;
        }
    }
    for i in 0..n / 4 {
        counts.insert(n + i, i);
    }
    let mut total = 0;
    let mut keys = 0;
    for (k, v) in &counts {
        total += v;
        keys ^= k;
    }
    println!("{} keys, {} hits, {} removed, total {}, xor {}", counts.len(), hits, removed, total, keys);
}
