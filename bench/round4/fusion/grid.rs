// Life-style neighbor counts over a w x w grid: each cell's eight neighbors through an array of offsets.
fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).and_then(|s| s.parse().ok()).unwrap_or(d)
}

fn main() {
    let w = arg(1, 1000);
    let reps = arg(2, 30);
    let mut s: i64 = 12345;
    let g: Vec<i64> = (0..w * w)
        .map(|_| {
            s = (s * 1103515245 + 12345) % 2147483648;
            s % 3
        })
        .collect();
    let mut total: i64 = 0;
    for _ in 0..reps {
        for y in 1..w - 1 {
            for x in 1..w - 1 {
                let i = y * w + x;
                let live = [-1, 1, -w, w, -w - 1, -w + 1, w - 1, w + 1]
                    .iter()
                    .filter(|&&d| g[(i + d) as usize] == 1)
                    .count();
                if live == 3 || (live == 2 && g[i as usize] == 1) {
                    total += 1;
                }
            }
        }
    }
    println!("{}", total);
}
