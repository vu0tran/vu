// Idiomatic threaded Rust: a Vec of structs, the step split over OMP_NUM_THREADS threads (scoped).
#[derive(Clone, Copy)]
struct Particle { x: f64, y: f64, vx: f64, vy: f64, ax: f64, ay: f64, mass: f64, charge: f64, alive: bool, id: i64 }

fn integrate(ps: &mut [Particle], dt: f64, threads: usize) {
    let chunk = (ps.len() + threads - 1) / threads;
    std::thread::scope(|sc| {
        for part in ps.chunks_mut(chunk.max(1)) {
            sc.spawn(move || {
                for p in part.iter_mut() {
                    p.vx += p.ax * dt;
                    p.vy += p.ay * dt;
                    p.x += p.vx * dt;
                    p.y += p.vy * dt;
                }
            });
        }
    });
}

fn energy(ps: &[Particle]) -> f64 {
    let mut e = 0.0;
    for p in ps { e += 0.5 * p.mass * (p.vx * p.vx + p.vy * p.vy); }
    e
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(4000000);
    let steps: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(50);
    let threads: usize = std::env::var("OMP_NUM_THREADS").ok().and_then(|s| s.parse().ok()).unwrap_or(4);
    let mut ps: Vec<Particle> = Vec::new();
    let mut seed: u64 = 42;
    for i in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let r = ((seed >> 11) % 1000000) as f64 / 1000000.0;
        ps.push(Particle { x: r, y: 1.0 - r, vx: 0.0, vy: 0.0, ax: r * 0.01, ay: -r * 0.01, mass: 1.0 + r, charge: r - 0.5, alive: i % 3 != 0, id: i });
    }
    let mut e = 0.0;
    for s in 0..steps {
        integrate(&mut ps, 0.01, threads);
        if s % 10 == 0 { e += energy(&ps); }
    }
    std::hint::black_box((ps[0].charge, ps[0].id, ps[0].alive));
    println!("{:.6}", e);
}
