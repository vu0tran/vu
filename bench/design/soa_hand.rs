// The fastest Rust with std: struct-of-arrays written by hand (a Vec per field).
struct Ps { x: Vec<f64>, y: Vec<f64>, z: Vec<f64>, vx: Vec<f64>, vy: Vec<f64>, vz: Vec<f64>, m: Vec<f64>, q: Vec<f64> }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(1000000);
    let steps: usize = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(100);
    let mut ps = Ps { x: vec![], y: vec![], z: vec![], vx: vec![], vy: vec![], vz: vec![], m: vec![], q: vec![] };
    for i in 0..n {
        let f = i as f64;
        ps.x.push(f); ps.y.push(f * 0.5); ps.z.push(f * 0.25); ps.vx.push(1.0); ps.vy.push(0.5);
        ps.vz.push(0.25); ps.m.push(1.0 + f * 0.001); ps.q.push(0.0);
    }
    for _ in 0..steps {
        for (x, vx) in ps.x.iter_mut().zip(&ps.vx) { *x += vx * 0.01; }
        for (y, vy) in ps.y.iter_mut().zip(&ps.vy) { *y += vy * 0.01; }
    }
    let mut t = 0.0;
    for i in 0..n { t += ps.x[i] + ps.y[i]; }
    std::hint::black_box(ps.z[0] + ps.vz[0] + ps.m[0] + ps.q[0]);
    println!("{:.6}", t);
}
