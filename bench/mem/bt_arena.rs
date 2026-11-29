// binary-trees in Rust with an arena (std only): nodes in a Vec, children by index, the arena cleared
// after each tree; the shape the fastest single-threaded entries use (bumpalo / typed-arena).
struct Node { l: u32, r: u32 }
const NIL: u32 = u32::MAX;
fn make(a: &mut Vec<Node>, d: i32) -> u32 {
    let (l, r) = if d == 0 { (NIL, NIL) } else { (make(a, d - 1), make(a, d - 1)) };
    a.push(Node { l, r });
    (a.len() - 1) as u32
}
fn check(a: &[Node], i: u32) -> i64 {
    let n = &a[i as usize];
    if n.l == NIL { 1 } else { 1 + check(a, n.l) + check(a, n.r) }
}
fn main() {
    let n: i32 = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(10);
    let max_depth = std::cmp::max(6, n);
    let stretch = max_depth + 1;
    let mut a = Vec::new();
    let t = make(&mut a, stretch);
    println!("stretch tree of depth {}\t check: {}", stretch, check(&a, t));
    let mut ll = Vec::new();
    let long = make(&mut ll, max_depth);
    let mut d = 4;
    while d <= max_depth {
        let iters = 1 << (max_depth - d + 4);
        let mut total = 0;
        for _ in 0..iters { a.clear(); let t = make(&mut a, d); total += check(&a, t); }
        println!("{}\t trees of depth {}\t check: {}", iters, d, total);
        d += 2;
    }
    println!("long lived tree of depth {}\t check: {}", max_depth, check(&ll, long));
}
