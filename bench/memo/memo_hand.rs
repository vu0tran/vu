// memo.vu in Rust with a hand-written memo: a HashMap per recursion, keyed by what a person would key
// it on (the indices, not the strings: the strings are fixed for each top-level call).
use std::collections::HashMap;

fn ed(a: &[u8], b: &[u8], i: usize, j: usize, m: &mut HashMap<(usize, usize), i64>) -> i64 {
    if i == a.len() { return (b.len() - j) as i64; }
    if j == b.len() { return (a.len() - i) as i64; }
    if let Some(&v) = m.get(&(i, j)) { return v; }
    let r = if a[i] == b[j] {
        ed(a, b, i + 1, j + 1, m)
    } else {
        let x = ed(a, b, i + 1, j, m);
        let y = ed(a, b, i, j + 1, m);
        let z = ed(a, b, i + 1, j + 1, m);
        x.min(y).min(z) + 1
    };
    m.insert((i, j), r);
    r
}

fn wb(text: &[u8], dict: &[&[u8]], i: usize, m: &mut HashMap<usize, i64>) -> i64 {
    if i == text.len() { return 1; }
    if let Some(&v) = m.get(&i) { return v; }
    let mut total = 0;
    for w in dict {
        if text[i..].starts_with(w) { total = (total + wb(text, dict, i + w.len(), m)) % 1000000007; }
    }
    m.insert(i, total);
    total
}

fn part(n: i64, k: i64, m: &mut HashMap<(i64, i64), i64>) -> i64 {
    if n == 0 { return 1; }
    if n < 0 || k == 0 { return 0; }
    if let Some(&v) = m.get(&(n, k)) { return v; }
    let r = (part(n, k - 1, m) + part(n - k, k, m)) % 1000000007;
    m.insert((n, k), r);
    r
}

#[inline(never)]
fn mixer(x: i64) -> i64 {
    ((x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407)) as u64 >> 17) as i64
}

fn word(seed: &mut i64, n: i64) -> Vec<u8> {
    let mut s = Vec::new();
    for _ in 0..n {
        *seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        s.push(b"abcd"[((*seed as u64 >> 33) % 4) as usize]);
    }
    s
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let kernel: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1);
    let size: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(100);
    let mut total: i64 = 0;
    if kernel == 1 {
        let mut seed: i64 = 42;
        let mut m = HashMap::new();
        for _ in 0..size {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let la = 7 + ((seed as u64 >> 40) % 4) as i64;
            let x = word(&mut seed, la);
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let lb = 7 + ((seed as u64 >> 40) % 4) as i64;
            let y = word(&mut seed, lb);
            m.clear();
            total += ed(&x, &y, 0, 0, &mut m);
        }
    } else if kernel == 2 {
        let mut text = vec![b'a'; size as usize];
        text.push(b'b');
        let dict: Vec<&[u8]> = vec![b"a", b"aa", b"aaa", b"aaaa", b"ab", b"b"];
        total = wb(&text, &dict, 0, &mut HashMap::new());
        total = (total + wb(&text[1..], &dict, 0, &mut HashMap::new())) % 1000000007;
    } else if kernel == 3 {
        total = part(size, size, &mut HashMap::new());
    } else {
        let mut x: i64 = 1;
        for i in 0..size * 1000000 {
            x = mixer(x + i);
            total = total.wrapping_add(x);
        }
    }
    println!("{}", total);
}
