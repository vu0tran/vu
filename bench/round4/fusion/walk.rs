// A flat 4-ary tree (children in four columns, -1 for none) walked with a stack.
fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).and_then(|s| s.parse().ok()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 1000000);
    let reps = arg(2, 20);
    let kid = |k: i64| if k < n { k } else { -1 };
    let a: Vec<i64> = (0..n).map(|i| kid(4 * i + 1)).collect();
    let b: Vec<i64> = (0..n).map(|i| kid(4 * i + 2)).collect();
    let c: Vec<i64> = (0..n).map(|i| kid(4 * i + 3)).collect();
    let d: Vec<i64> = (0..n).map(|i| kid(4 * i + 4)).collect();
    let val: Vec<i64> = (0..n).map(|i| i % 7).collect();
    let mut total: i64 = 0;
    let mut stack: Vec<i64> = Vec::new();
    for _ in 0..reps {
        stack.push(0);
        while let Some(x) = stack.pop() {
            let x = x as usize;
            total += val[x];
            stack.extend([a[x], b[x], c[x], d[x]].into_iter().filter(|ch| *ch >= 0));
        }
    }
    println!("{}", total);
}
