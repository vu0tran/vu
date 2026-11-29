// twin of examples/binarytrees.vu: Box-allocated trees, single thread
struct Tree { l: Option<Box<Tree>>, r: Option<Box<Tree>> }
fn make(d: u32) -> Box<Tree> {
    if d == 0 { Box::new(Tree { l: None, r: None }) } else { Box::new(Tree { l: Some(make(d - 1)), r: Some(make(d - 1)) }) }
}
fn check(t: &Tree) -> u64 {
    let mut n = 1;
    if let Some(l) = &t.l { n += check(l); }
    if let Some(r) = &t.r { n += check(r); }
    n
}
fn main() {
    let n: u32 = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(10);
    let max_depth = std::cmp::max(6, n);
    let stretch = max_depth + 1;
    println!("stretch tree of depth {}\t check: {}", stretch, check(&make(stretch)));
    let long = make(max_depth);
    let mut d = 4;
    while d <= max_depth {
        let iters = 1u64 << (max_depth - d + 4);
        let mut total = 0;
        for _ in 0..iters { total += check(&make(d)); }
        println!("{}\t trees of depth {}\t check: {}", iters, d, total);
        d += 2;
    }
    println!("long lived tree of depth {}\t check: {}", max_depth, check(&long));
}
