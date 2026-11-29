// Idiomatic Rust: a Vec of structs.
#[derive(Clone, Copy)]
struct P { x: f64, y: f64, z: f64, vx: f64, vy: f64, vz: f64, m: f64, q: f64 }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let steps: usize = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(100);
    let mut ps: Vec<P> = Vec::new();
    for i in 0..n {
        let f = i as f64;
        ps.push(P { x: f, y: f * 0.5, z: f * 0.25, vx: 1.0, vy: 0.5, vz: 0.25, m: 1.0 + f * 0.001, q: 0.0 });
    }
    for _ in 0..steps {
        for p in ps.iter_mut() {
            p.x += p.vx * 0.01; p.z += p.vz * 0.01; p.q += p.m * 0.001; p.vx *= 0.999; p.vy *= 0.999; p.vz *= 0.999; p.m += 0.0;
            p.y += p.vy * 0.01;
        }
    }
    let mut t = 0.0;
    for p in &ps { t += p.x + p.y; }
    std::hint::black_box(ps[0].z + ps[0].vz + ps[0].m + ps[0].q);
    println!("{:.6}", t);
}
