// Counts pairs of neighbouring bytes across generated words and prints the 10 most common.
use std::collections::HashMap;
fn rnd(s: &mut i64, n: i64) -> i64 {
    *s = (*s * 1103515245 + 12345) % 2147483648;
    (*s / 65536) % n
}

fn word(k: i64) -> String {
    const SYL: [&str; 8] = ["ka", "to", "mi", "ra", "ne", "su", "lo", "vi"];
    let mut w = String::new();
    let mut x = k;
    for _ in 0..3 {
        w.push_str(SYL[(x % 8) as usize]);
        x /= 8;
    }
    w
}

fn main() {
    let mut seed = 21;
    let mut counts: HashMap<i64, i64> = HashMap::new();
    for _ in 0..300000 {
        let w = format!("{} {}", word(rnd(&mut seed, 512)), word(rnd(&mut seed, 512)));
        for p in w.as_bytes().windows(2) {
            *counts.entry(p[0] as i64 * 256 + p[1] as i64).or_insert(0) += 1;
        }
    }
    let mut top: Vec<(i64, i64)> = counts.into_iter().collect();
    top.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    println!("{} pairs", top.len());
    for (key, n) in top.iter().take(10) {
        println!("{} {} {}", key / 256, key % 256, n);
    }
}
