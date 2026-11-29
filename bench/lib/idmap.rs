// idmap: a HashMap<i64, i64> keyed by ids handed out in order: add N, look N random ids up (a third
// of them past the last), update N/2, retire the oldest N/4, add N/2 more, and total what's left (in
// any order).
use std::collections::HashMap;

fn next(s: &mut u64) -> i64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    (*s >> 33) as i64
}

fn main() {
    let n: i64 = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(2000000);
    let mut seed: u64 = 7;
    let mut m: HashMap<i64, i64> = HashMap::new();
    for i in 0..n {
        m.insert(i, next(&mut seed) % 1000);
    }
    let mut hits = 0;
    for _ in 0..n {
        let k = next(&mut seed) % (n + n / 2);
        if let Some(c) = m.get(&k) {
            hits += c;
        }
    }
    for _ in 0..n / 2 {
        let k = next(&mut seed) % n;
        *m.entry(k).or_insert(0) += 1;
    }
    let mut removed = 0;
    for i in 0..n / 4 {
        if m.remove(&i).is_some() {
            removed += 1;
        }
    }
    for i in 0..n / 2 {
        m.insert(n + i, i);
    }
    let mut total = 0;
    let mut keys = 0;
    for (k, v) in &m {
        total += v;
        keys ^= k * 7919 + v;
    }
    println!("{} ids, {} hits, {} removed, total {}, xor {}", m.len(), hits, removed, total, keys);
}
