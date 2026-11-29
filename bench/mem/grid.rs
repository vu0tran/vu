// Twin of grid.vu: Vec<Vec<i64>> rebuilt every step.
fn step(g: &Vec<Vec<i64>>) -> Vec<Vec<i64>> {
    let n = g.len();
    let mut out = Vec::new();
    for i in 0..n {
        let up = &g[(i + n - 1) % n];
        let row = &g[i];
        let down = &g[(i + 1) % n];
        let mut r = Vec::with_capacity(n);
        for j in 0..n {
            let l = (j + n - 1) % n;
            let rt = (j + 1) % n;
            r.push((up[j] + down[j] + row[l] + row[rt] + 4 * row[j]) / 8);
        }
        out.push(r);
    }
    out
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(2000);
    let steps: usize = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(40);
    let mut g: Vec<Vec<i64>> = Vec::new();
    for i in 0..n {
        let mut r = Vec::new();
        for j in 0..n { r.push(((i * 7919 + j * 104729) % 1000) as i64); }
        g.push(r);
    }
    for _ in 0..steps { g = step(&g); }
    let mut s = 0i64;
    for r in &g { for &v in r { s += v; } }
    println!("{}", s);
}
