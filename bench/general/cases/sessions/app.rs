// Sessions keyed by text ids: each request renews or opens one; counts hits, expiries and opens.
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
    let mut seed = 9;
    let mut expires: HashMap<String, i64> = HashMap::new();
    let (mut hits, mut expired, mut opened) = (0, 0, 0);
    for t in 0..500000i64 {
        let id = format!("sess-{}-{}", rnd(&mut seed, 30000), rnd(&mut seed, 4));
        match expires.get(&id) {
            Some(&e) if e > t => hits += 1,
            Some(_) => expired += 1,
            None => opened += 1,
        }
        expires.insert(id, t + 20000 + rnd(&mut seed, 20000));
    }
    println!("{} {} {} {}", hits, expired, opened, expires.len());
}
