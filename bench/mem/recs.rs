// Twin of recs.vu: Vec of structs that own a Vec.
struct Rec { id: i64, score: f64, tags: Vec<i64> }

fn make(n: i64, seed: i64) -> Vec<Rec> {
    let mut out = Vec::new();
    let mut x = seed;
    for i in 0..n {
        x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let ux = x as u64;
        let mut tags = Vec::new();
        for t in 0..(ux >> 60) + 1 { tags.push(((ux >> (t * 3)) & 1023) as i64); }
        out.push(Rec { id: i, score: ((ux >> 40) % 1000) as i64 as f64 / 10.0, tags });
    }
    out
}

fn bump(rs: &[Rec]) -> Vec<Rec> {
    let mut out = Vec::new();
    for r in rs {
        let mut tags = Vec::new();
        for &t in &r.tags { tags.push(t * 2); }
        out.push(Rec { id: r.id, score: r.score * 1.5, tags });
    }
    out
}

fn keep_even(rs: Vec<Rec>) -> Vec<Rec> {
    let mut out = Vec::new();
    let mut all = rs;
    while let Some(r) = all.pop() { if r.tags[0] % 4 == 0 { out.push(r); } }
    out
}

fn total(rs: &[Rec]) -> i64 {
    let mut s = 0;
    for r in rs { s += r.id + r.score as i64; for &t in &r.tags { s += t; } }
    s
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(200000);
    let rounds: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(10);
    let mut sum = 0i64;
    for k in 0..rounds {
        let a = make(n, k);
        let b = bump(&a);
        let c = keep_even(b);
        sum += total(&a) + total(&c) + c.len() as i64;
    }
    println!("{}", sum);
}
