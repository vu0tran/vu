// memo.vu in Rust, the same recursion with no memo.
fn ed(a: &[u8], b: &[u8], i: usize, j: usize) -> i64 {
    if i == a.len() { return (b.len() - j) as i64; }
    if j == b.len() { return (a.len() - i) as i64; }
    if a[i] == b[j] { return ed(a, b, i + 1, j + 1); }
    let x = ed(a, b, i + 1, j);
    let y = ed(a, b, i, j + 1);
    let z = ed(a, b, i + 1, j + 1);
    x.min(y).min(z) + 1
}

fn wb(text: &[u8], dict: &[&[u8]], i: usize) -> i64 {
    if i == text.len() { return 1; }
    let mut total = 0;
    for w in dict {
        if text[i..].starts_with(w) { total = (total + wb(text, dict, i + w.len())) % 1000000007; }
    }
    total
}

fn part(n: i64, k: i64) -> i64 {
    if n == 0 { return 1; }
    if n < 0 || k == 0 { return 0; }
    (part(n, k - 1) + part(n - k, k)) % 1000000007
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
        for _ in 0..size {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let la = 7 + ((seed as u64 >> 40) % 4) as i64;
            let x = word(&mut seed, la);
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let lb = 7 + ((seed as u64 >> 40) % 4) as i64;
            let y = word(&mut seed, lb);
            total += ed(&x, &y, 0, 0);
        }
    } else if kernel == 2 {
        let mut text = vec![b'a'; size as usize];
        text.push(b'b');
        let dict: Vec<&[u8]> = vec![b"a", b"aa", b"aaa", b"aaaa", b"ab", b"b"];
        total = wb(&text, &dict, 0);
        total = (total + wb(&text[1..], &dict, 0)) % 1000000007;
    } else if kernel == 3 {
        total = part(size, size);
    } else {
        let mut x: i64 = 1;
        for i in 0..size * 1000000 {
            x = mixer(x + i);
            total = total.wrapping_add(x);
        }
    }
    println!("{}", total);
}
