// Transfers between named accounts, refusing overdrafts; prints the 10 richest.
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
    let mut seed = 25;
    let mut bal: HashMap<String, i64> = (0..50000).map(|i| (format!("acct-{i}"), 1000)).collect();
    let mut refused = 0;
    let mut moved = 0;
    for _ in 0..400000 {
        let a = format!("acct-{}", rnd(&mut seed, 50000));
        let b = format!("acct-{}", rnd(&mut seed, 50000));
        let amt = 1 + rnd(&mut seed, 800);
        if a == b || bal[&a] < amt {
            refused += 1;
            continue;
        }
        *bal.get_mut(&a).unwrap() -= amt;
        *bal.get_mut(&b).unwrap() += amt;
        moved += amt;
    }
    let mut top: Vec<(&String, &i64)> = bal.iter().collect();
    top.sort_by(|x, y| y.1.cmp(x.1).then_with(|| x.0.cmp(y.0)));
    println!("{refused} refused, {moved} moved");
    for (name, b) in top.iter().take(10) {
        println!("{name} {b}");
    }
}
