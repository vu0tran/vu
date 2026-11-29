// Idiomatic Rust: a Vec of structs in a struct field, iterators.
#[derive(Clone, Copy)]
struct Particle { x: f64, y: f64, vx: f64, vy: f64, ax: f64, ay: f64, mass: f64, charge: f64, alive: bool, id: i64 }

struct World { ps: Vec<Particle>, time: f64 }

fn integrate(w: &mut World, dt: f64) {
    w.time += dt;
    for p in w.ps.iter_mut() {
        p.vx += p.ax * dt;
        p.vy += p.ay * dt;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}

fn energy(w: &World) -> f64 {
    let mut e = 0.0;
    for p in &w.ps { e += 0.5 * p.mass * (p.vx * p.vx + p.vy * p.vy); }
    e
}

fn live(w: &World) -> i64 { w.ps.iter().filter(|p| p.alive).count() as i64 }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let steps: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(100);
    let mut w = World { ps: Vec::new(), time: 0.0 };
    let mut seed: u64 = 42;
    for i in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let r = ((seed >> 11) % 1000000) as f64 / 1000000.0;
        w.ps.push(Particle { x: r, y: 1.0 - r, vx: 0.0, vy: 0.0, ax: r * 0.01, ay: -r * 0.01, mass: 1.0 + r, charge: r - 0.5, alive: i % 3 != 0, id: i });
    }
    let mut e = 0.0;
    let mut alive = 0;
    for _ in 0..steps {
        integrate(&mut w, 0.01);
        e += energy(&w);
        alive += live(&w);
    }
    std::hint::black_box((w.ps[0].charge, w.ps[0].id, w.ps[0].x, w.ps[0].y, w.time));
    println!("{:.6} {}", e, alive);
}
