// Idiomatic Rust: a Vec of 16-field structs.
#[derive(Clone, Copy)]
struct Rec { x: f64, y: f64, a: f64, b: f64, c: f64, d: f64, e: f64, f: f64, g: f64, h: f64, i: f64, j: f64, k: f64, l: f64, m: f64, n: f64 }

fn step(rs: &mut [Rec], dt: f64) { for r in rs.iter_mut() { r.x += r.y * dt; } }

fn checksum(rs: &[Rec]) -> f64 {
    let mut s = 0.0;
    for r in rs { s += r.x + r.y + r.a + r.b + r.c + r.d + r.e + r.f + r.g + r.h + r.i + r.j + r.k + r.l + r.m + r.n; }
    s
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(500000);
    let steps: usize = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(400);
    let mut rs: Vec<Rec> = Vec::new();
    for t in 0..n {
        let v = (t % 1000) as f64 * 0.001;
        rs.push(Rec { x: v, y: 1.0 - v, a: v, b: v, c: v, d: v, e: v, f: v, g: v, h: v, i: v, j: v, k: v, l: v, m: v, n: v });
    }
    let mut total = 0.0;
    for s in 0..steps {
        step(&mut rs, 0.01);
        if s % 8 == 0 { total += checksum(&rs); }
    }
    println!("{:.4}", total);
}
