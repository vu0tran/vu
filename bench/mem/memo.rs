// Twin of memo.vu: a memo table of Option<i64>.
fn main() {
    let n: i64 = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(3000000);
    let mut memo: Vec<Option<i64>> = Vec::new();
    for _ in 0..n { memo.push(None); }
    memo[1] = Some(1);
    let (mut best, mut best_at) = (0i64, 0i64);
    for start in 1..n {
        let mut x = start;
        let mut steps = 0i64;
        let known;
        loop {
            if x < n { if let Some(m) = memo[x as usize] { known = m; break; } }
            if x % 2 == 0 { x /= 2 } else { x = x.checked_mul(3).unwrap().checked_add(1).unwrap() }
            steps += 1;
        }
        let total = steps + known;
        memo[start as usize] = Some(total);
        if total > best { best = total; best_at = start; }
    }
    println!("{} {}", best_at, best);
}
