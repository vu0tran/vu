// Idiomatic Rust: a Vec of 8-field structs, the same branchy per-row scoring.
#[derive(Clone, Copy)]
struct Row { kind: i64, qty: i64, price: i64, region: i64, flags: i64, day: i64, src: i64, dst: i64 }

fn score(rows: &[Row]) -> i64 {
    let mut s = 0;
    for r in rows {
        let mut v;
        if r.kind == 0 { if r.qty > 50 { v = r.qty * 3; } else { v = r.qty + 7; } }
        else if r.kind == 1 { v = r.price % 97; if v > 40 { v -= 13; } }
        else if r.kind == 2 { v = (r.qty * r.price) % 1009; }
        else { v = r.price / 7 + r.qty / 3; if v % 2 == 0 { v += 1; } }
        s += v;
    }
    s
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(2000000);
    let reps: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(20);
    let mut rows: Vec<Row> = Vec::new();
    let mut seed: u64 = 1;
    for i in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let r = (seed >> 20) as i64;
        rows.push(Row { kind: r % 4, qty: (r >> 3) % 100, price: (r >> 10) % 1000, region: (r >> 20) % 9, flags: 0, day: i % 365, src: i, dst: i });
    }
    let mut total = 0;
    for _ in 0..reps { total += score(&rows) % 1000003; }
    std::hint::black_box((rows[0].region, rows[0].flags, rows[0].day, rows[0].src, rows[0].dst));
    println!("{}", total);
}
