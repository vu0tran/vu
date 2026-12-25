// Counts words in generated text and prints the 20 most common.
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
    let mut seed = 42;
    let mut counts: HashMap<String, i64> = HashMap::new();
    let mut bytes = 0;
    for _ in 0..400000 {
        let r = rnd(&mut seed, 512);
        let w = word(r * r / 512);
        bytes += w.len();
        *counts.entry(w).or_insert(0) += 1;
    }
    let mut top: Vec<(String, i64)> = counts.into_iter().collect();
    top.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
    println!("{} words, {} bytes", top.len(), bytes);
    for (w, n) in top.iter().take(20) {
        println!("{w} {n}");
    }
}
