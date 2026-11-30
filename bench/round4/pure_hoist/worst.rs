// Worst case (twin of worst.vu): the weight called in two ifs that never both run.
fn weight(w: &str) -> i64 {
    let mut s = 0;
    for (i, &c) in w.as_bytes().iter().enumerate() {
        let c = c as i64;
        if (97..=122).contains(&c) {
            s += (c - 96) * (i as i64 + 1);
        } else {
            s += 1;
        }
    }
    s
}

fn main() {
    let n: i64 = std::env::var("N").ok().and_then(|s| s.parse().ok()).unwrap_or(2000000);
    let mut words: Vec<String> = Vec::new();
    let mut x: i64 = 12345;
    for _ in 0..n {
        x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let len = 3 + ((x >> 40) % 12 + 12) % 12;
        let mut w = String::new();
        for j in 0..len {
            w.push((97 + ((x >> (j * 2 + 3)) % 26 + 26) % 26) as u8 as char);
        }
        words.push(w);
    }
    let mut total = 0;
    let mut count = 0;
    for w in &words {
        if w.len() % 2 == 0 {
            total += weight(w);
        }
        if w.len() % 2 == 1 {
            count += weight(w) % 7;
        }
    }
    println!("{} {}", count, total);
}
