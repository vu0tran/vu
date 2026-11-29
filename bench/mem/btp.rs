// Twin of btp.vu: binary-trees with Box, each depth on its own thread (std::thread::scope).
struct Tree { l: Option<Box<Tree>>, r: Option<Box<Tree>> }
fn make(d: i32) -> Box<Tree> {
    if d == 0 { Box::new(Tree { l: None, r: None }) } else { Box::new(Tree { l: Some(make(d - 1)), r: Some(make(d - 1)) }) }
}
fn check(t: &Tree) -> i64 {
    let mut n = 1;
    if let Some(l) = &t.l { n += check(l); }
    if let Some(r) = &t.r { n += check(r); }
    n
}
fn main() {
    let n: i32 = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(10);
    let max_depth = std::cmp::max(6, n);
    let stretch = max_depth + 1;
    println!("stretch tree of depth {}\t check: {}", stretch, check(&make(stretch)));
    let long = make(max_depth);
    let depths: Vec<i32> = (4..=max_depth).step_by(2).collect();
    let totals: Vec<i64> = std::thread::scope(|s| {
        let hs: Vec<_> = depths.iter().map(|&d| s.spawn(move || {
            let iters = 1 << (max_depth - d + 4);
            let mut total = 0;
            for _ in 0..iters { total += check(&make(d)); }
            total
        })).collect();
        hs.into_iter().map(|h| h.join().unwrap()).collect()
    });
    for (i, &d) in depths.iter().enumerate() {
        println!("{}\t trees of depth {}\t check: {}", 1 << (max_depth - d + 4), d, totals[i]);
    }
    println!("long lived tree of depth {}\t check: {}", max_depth, check(&long));
}
