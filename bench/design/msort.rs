// Idiomatic Rust: the same generic merge sort, the order a closure (monomorphized per closure).
#[derive(Clone, Copy)]
struct Rec { key: i64, val: i64, grp: i64 }

fn msort<T: Copy, F: Fn(&T, &T) -> bool>(xs: &mut [T], tmp: &mut [T], lo: usize, hi: usize, less: &F) {
    if hi - lo < 2 { return; }
    let mid = (lo + hi) / 2;
    msort(xs, tmp, lo, mid, less);
    msort(xs, tmp, mid, hi, less);
    let (mut i, mut j, mut k) = (lo, mid, lo);
    while i < mid && j < hi {
        if less(&xs[j], &xs[i]) { tmp[k] = xs[j]; j += 1; } else { tmp[k] = xs[i]; i += 1; }
        k += 1;
    }
    while i < mid { tmp[k] = xs[i]; i += 1; k += 1; }
    while j < hi { tmp[k] = xs[j]; j += 1; k += 1; }
    for t in lo..hi { xs[t] = tmp[t]; }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let mut xs: Vec<Rec> = Vec::new();
    let mut seed: u64 = 99;
    for i in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let r = (seed >> 16) as i64;
        xs.push(Rec { key: r % 1000000, val: i as i64, grp: (r >> 20) % 100 });
    }
    let mut tmp = xs.clone();
    let mut check = 0;
    let len = xs.len();
    msort(&mut xs, &mut tmp, 0, len, &|a: &Rec, b: &Rec| a.key < b.key);
    check += xs[n / 2].val;
    msort(&mut xs, &mut tmp, 0, len, &|a: &Rec, b: &Rec| a.grp < b.grp || (a.grp == b.grp && a.val > b.val));
    check += xs[n / 3].val;
    msort(&mut xs, &mut tmp, 0, len, &|a: &Rec, b: &Rec| a.val < b.val);
    check += xs[n / 4].key;
    println!("{}", check);
}
