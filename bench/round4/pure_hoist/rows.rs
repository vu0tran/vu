// Rows (twin of rows.vu): the row's factor is computed in the inner loop where it's used.
fn steps(n: i64) -> i64 {
    let mut x = n;
    let mut s = 0;
    while x != 1 {
        if x % 2 == 0 {
            x /= 2;
        } else {
            x = 3 * x + 1;
        }
        s += 1;
    }
    s
}

fn main() {
    let rows: i64 = std::env::var("R").ok().and_then(|s| s.parse().ok()).unwrap_or(3000);
    let cols: i64 = std::env::var("C").ok().and_then(|s| s.parse().ok()).unwrap_or(2000);
    let mut grid: Vec<i64> = Vec::new();
    for r in 0..rows {
        for c in 0..cols {
            grid.push((c * steps(r + 1000001)) % 1009);
        }
    }
    let mut h: i64 = 0;
    for &v in &grid {
        h = (h * 31 + v) % 1000000007;
    }
    println!("{} {}", grid.len(), h);
}
