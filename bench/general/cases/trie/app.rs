// Inserts words into a trie kept in a map and counts words under each queried prefix.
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
    let mut seed = 5;
    let mut kids: HashMap<i64, usize> = HashMap::new();
    let mut count: Vec<i64> = vec![0];
    for _ in 0..200000 {
        let mut w = word(rnd(&mut seed, 512));
        w.push_str(&word(rnd(&mut seed, 64)));
        let mut node = 0usize;
        for &c in w.as_bytes() {
            let key = node as i64 * 256 + c as i64;
            let next = count.len();
            node = *kids.entry(key).or_insert(next);
            if node == next {
                count.push(0);
            }
            count[node] += 1;
        }
    }
    let mut hits = 0;
    for _ in 0..200000 {
        let full = word(rnd(&mut seed, 512));
        let cut = 2 + rnd(&mut seed, 4) as usize;
        let mut node = 0usize;
        let mut ok = true;
        for &c in full[..cut].as_bytes() {
            match kids.get(&(node as i64 * 256 + c as i64)) {
                Some(&n) => node = n,
                None => {
                    ok = false;
                    break;
                }
            }
        }
        if ok {
            hits += count[node];
        }
    }
    println!("{} nodes, {} hits", count.len(), hits);
}
