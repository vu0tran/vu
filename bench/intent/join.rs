// join, idiomatic Rust: a HashMap (std, SipHash) from the smaller side, probed for each fact row.
use std::collections::HashMap;

#[derive(Clone, Copy)]
struct Row { key: i64, val: i64 }
#[derive(Clone, Copy)]
struct Dim { id: i64, w: i64 }

fn next(s: &mut u64) -> i64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    (*s >> 16) as i64
}

fn scatter(x: i64) -> i64 { ((x as u64).wrapping_mul(0x9E3779B97F4A7C15) >> 20) as i64 }

fn keyof(r: i64, mode: i64) -> i64 {
    match mode {
        0 => r % 1000,
        1 => r % 2000000,
        _ => scatter(r % 2000000),
    }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(10000000);
    let mode: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(1);
    let mut rows: Vec<Row> = Vec::new();
    let mut seed: u64 = 42;
    for _ in 0..n {
        let r = next(&mut seed);
        rows.push(Row { key: keyof(r, mode), val: (r >> 24) % 1000 });
    }
    let mut dim: Vec<Dim> = Vec::new();
    for i in 0..1000000i64 {
        dim.push(Dim { id: if mode == 1 { i } else { scatter(i) }, w: (i * 7919) % 1000 });
    }
    let mut ws: HashMap<i64, i64> = HashMap::new();
    for d in &dim {
        ws.insert(d.id, d.w);
    }
    let mut matches: i64 = 0;
    let mut sum: i64 = 0;
    for row in &rows {
        if let Some(w) = ws.get(&row.key) {
            matches += 1;
            sum += w * row.val;
        }
    }
    println!("{} matches, sum {}", matches, sum);
}
