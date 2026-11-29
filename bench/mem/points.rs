// Twin of points.vu: a Vec of small Copy structs, updated in place, stable-sorted by a key.
#[derive(Clone, Copy)]
struct P { x: f64, y: f64, vx: f64, vy: f64, id: i64, alive: bool }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(1000000);
    let steps: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(30);
    let mut ps: Vec<P> = Vec::new();
    let mut s: i64 = 7;
    for i in 0..n {
        s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let a = (((s as u64) >> 33) % 1000) as f64;
        let b = (((s as u64) >> 13) % 1000) as f64;
        ps.push(P { x: a, y: b, vx: (a - 500.0) / 100.0, vy: (b - 500.0) / 100.0, id: i, alive: true });
    }
    for _ in 0..steps {
        for p in ps.iter_mut() {
            p.x += p.vx;
            p.y += p.vy;
            if p.x < 0.0 || p.x > 1000.0 { p.vx = -p.vx; }
            if p.y < 0.0 || p.y > 1000.0 { p.vy = -p.vy; }
            if p.x * p.y > 990000.0 { p.alive = false; }
        }
    }
    ps.sort_by(|a, b| a.x.partial_cmp(&b.x).unwrap());
    let mut t = 0.0;
    let mut alive = 0;
    for i in 0..ps.len() {
        t += ps[i].x * ((i % 7) as f64) + ps[i].y;
        if ps[i].alive { alive += 1; }
    }
    println!("{:.3} {} {}", t, alive, ps[0].id);
}
