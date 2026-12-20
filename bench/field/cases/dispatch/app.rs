fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let n = a[0] as usize;
    let mut free = vec![0; n];
    let mut xs = vec![50; n];
    let mut ys = vec![50; n];
    let (mut accepted, mut missed, mut wait, mut empty) = (0, 0, 0, 0);
    for row in a[1..].chunks_exact(6) {
        let [t, x, y, dx, dy, limit]: [i64; 6] = row.try_into().unwrap();
        let (mut best, mut id, mut extra) = (t + limit + 1, None, 0);
        for j in 0..n {
            let ready = t.max(free[j]);
            if ready >= best {
                continue;
            }
            let travel = (xs[j] - x).abs() + (ys[j] - y).abs();
            if ready + travel < best {
                best = ready + travel;
                id = Some(j);
                extra = travel;
            }
        }
        if let Some(j) = id {
            accepted += 1;
            wait += best - t;
            empty += extra;
            xs[j] = dx;
            ys[j] = dy;
            free[j] = best + (dx - x).abs() + (dy - y).abs();
        } else {
            missed += 1;
        }
    }
    println!("{accepted} {missed} {wait} {empty}");
    for j in 0..n {
        println!("{} {} {}", free[j], xs[j], ys[j]);
    }
}
