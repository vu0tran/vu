// Twin of bst.c's plain loop: the same tree in a Vec of 24-byte nodes (usize links, usize::MAX for
// none), built the same way, then Q lookups from a list.
use std::time::Instant;
const NIL: usize = usize::MAX;
struct Node { key: i64, left: usize, right: usize }
fn lcg(x: u64) -> u64 { x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) }
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(10000000);
    let q: usize = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(4000000);
    let mut t: Vec<Node> = Vec::with_capacity(n);
    let mut x: u64 = 12345;
    for _ in 0..n { x = lcg(x); t.push(Node { key: (x >> 24) as i64, left: NIL, right: NIL }); }
    let mut ord: Vec<usize> = (0..n).collect();
    ord.sort_unstable_by_key(|&i| (t[i].key, i));
    let mut st: Vec<usize> = Vec::new();
    for j in 0..n {
        let i = ord[j];
        if j > 0 && t[ord[j - 1]].key == t[i].key { continue; }
        let mut last = NIL;
        while let Some(&top) = st.last() { if top > i { last = top; st.pop(); } else { break; } }
        t[i].left = last;
        if let Some(&top) = st.last() { t[top].right = i; }
        st.push(i);
    }
    let root = if st.is_empty() { NIL } else { st[0] };
    let mut keys: Vec<i64> = Vec::with_capacity(q);
    let (mut x, mut y): (u64, u64) = (999, 12345);
    for i in 0..q {
        if i & 1 == 1 { x = lcg(x); keys.push((x >> 24) as i64); }
        else { for _ in 0..1 + (i % 5) { y = lcg(y); } keys.push((y >> 24) as i64); }
    }
    let t0 = Instant::now();
    let (mut hits, mut sum) = (0i64, 0i64);
    for &k in &keys {
        let mut c = root;
        while c != NIL {
            let nd = &t[c];
            if k < nd.key { c = nd.left } else if k > nd.key { c = nd.right } else { hits += 1; sum += c as i64; break; }
        }
    }
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    println!("hits {} sum {}", hits, sum);
}
