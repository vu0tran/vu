// Twin of rows.vu: Rust reorders these fields itself (32 bytes a row).
struct Row { live: bool, id: i64, kind: u8, score: f64, seen: bool, hits: i32 }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(2000000);
    let passes: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(20);
    let mut rows: Vec<Row> = Vec::new();
    let mut x: i64 = 1;
    for i in 0..n {
        x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let u = x as u64;
        rows.push(Row { live: u >> 63 == 0, id: i, kind: ((u >> 20) & 7) as u8, score: ((u >> 30) % 1000) as f64, seen: false, hits: 0 });
    }
    let mut total: i64 = 0;
    for p in 0..passes {
        for r in rows.iter_mut() {
            if r.live && r.kind as i64 == p % 8 {
                r.hits = r.hits.checked_add(1).unwrap();
                r.seen = true;
                r.score *= 0.5;
            }
        }
    }
    for r in &rows {
        if r.seen { total += r.hits as i64 + r.score as i64 + r.id % 3; }
    }
    println!("{}", total);
}
