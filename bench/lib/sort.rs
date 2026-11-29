// sort: sort N pseudo-random Ints, N Strings and N structs (by a key, and by a comparison), plus
// an already-sorted and a reversed list; print checksums.
struct Rec {
    id: i64,
    score: i64,
    name: String,
}

fn next(s: &mut u64) -> i64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    (*s >> 33) as i64
}

fn sum_ints(xs: &[i64]) -> i64 {
    let mut h: i64 = 0;
    for (i, &x) in xs.iter().enumerate() {
        h = h.wrapping_mul(31).wrapping_add(x.wrapping_mul(i as i64 + 1));
    }
    h
}

fn main() {
    let n: usize = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let mut seed: u64 = 42;
    let ints: Vec<i64> = (0..n).map(|_| next(&mut seed) % 1000000000).collect();
    let mut a = ints.clone();
    a.sort_unstable();
    println!("ints {} {} {}", sum_ints(&a), a[0], a[n - 1]);
    a.sort_unstable_by(|x, y| y.cmp(x));
    println!("reversed {}", sum_ints(&a));
    a.sort_unstable();
    println!("again {}", sum_ints(&a));
    let mut strs: Vec<String> = (0..n).map(|_| format!("k{}", next(&mut seed) % 100000000)).collect();
    strs.sort();
    let mut h: i64 = 0;
    for (i, s) in strs.iter().enumerate() {
        h = h
            .wrapping_mul(31)
            .wrapping_add((s.len() as i64).wrapping_mul(i as i64 + 1))
            .wrapping_add(*s.as_bytes().last().unwrap() as i64);
    }
    println!("strs {} {} {}", h, strs[0], strs[n - 1]);
    let mut recs: Vec<Rec> = Vec::new();
    for i in 0..n {
        let sc = next(&mut seed) % 1000;
        recs.push(Rec { id: i as i64, score: sc, name: format!("n{}", next(&mut seed) % 50000) });
    }
    recs.sort_by_key(|r| r.score);
    h = 0;
    for r in &recs {
        h = h.wrapping_mul(31).wrapping_add(r.id);
    }
    println!("by score {}", h);
    recs.sort_by(|x, y| x.name.cmp(&y.name).then_with(|| y.score.cmp(&x.score)));
    h = 0;
    for r in &recs {
        h = h.wrapping_mul(31).wrapping_add(r.id);
    }
    println!("by name {} {} {}", h, recs[0].name, recs[n - 1].name);
}
