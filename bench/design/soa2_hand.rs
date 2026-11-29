// The fastest Rust with std we wrote: struct-of-arrays by hand (a Vec per field), zipped iterators.
struct Ps { x: Vec<f64>, y: Vec<f64>, vx: Vec<f64>, vy: Vec<f64>, ax: Vec<f64>, ay: Vec<f64>, mass: Vec<f64>, charge: Vec<f64>, alive: Vec<bool>, id: Vec<i64> }

fn integrate(ps: &mut Ps, dt: f64) {
    for (vx, ax) in ps.vx.iter_mut().zip(&ps.ax) { *vx += ax * dt; }
    for (vy, ay) in ps.vy.iter_mut().zip(&ps.ay) { *vy += ay * dt; }
    for (x, vx) in ps.x.iter_mut().zip(&ps.vx) { *x += vx * dt; }
    for (y, vy) in ps.y.iter_mut().zip(&ps.vy) { *y += vy * dt; }
}

fn energy(ps: &Ps) -> f64 {
    let mut e = 0.0;
    for ((m, vx), vy) in ps.mass.iter().zip(&ps.vx).zip(&ps.vy) { e += 0.5 * m * (vx * vx + vy * vy); }
    e
}

fn live(ps: &Ps) -> i64 { ps.alive.iter().filter(|&&a| a).count() as i64 }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let steps: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(100);
    let mut ps = Ps { x: vec![], y: vec![], vx: vec![], vy: vec![], ax: vec![], ay: vec![], mass: vec![], charge: vec![], alive: vec![], id: vec![] };
    let mut seed: u64 = 42;
    for i in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let r = ((seed >> 11) % 1000000) as f64 / 1000000.0;
        ps.x.push(r); ps.y.push(1.0 - r); ps.vx.push(0.0); ps.vy.push(0.0); ps.ax.push(r * 0.01);
        ps.ay.push(-r * 0.01); ps.mass.push(1.0 + r); ps.charge.push(r - 0.5); ps.alive.push(i % 3 != 0); ps.id.push(i);
    }
    let mut e = 0.0;
    let mut alive = 0;
    for _ in 0..steps {
        integrate(&mut ps, 0.01);
        e += energy(&ps);
        alive += live(&ps);
    }
    std::hint::black_box((ps.charge[0], ps.id[0], ps.x[0], ps.y[0]));
    println!("{:.6} {}", e, alive);
}
