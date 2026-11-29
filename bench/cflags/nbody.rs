// twin of examples/nbody.vu (same fma placement, so the same output)
const PI: f64 = 3.141592653589793;
const SOLAR_MASS: f64 = 4.0 * PI * PI;
const DAYS: f64 = 365.24;
#[derive(Clone, Copy)]
struct Body { x: f64, y: f64, z: f64, vx: f64, vy: f64, vz: f64, mass: f64 }
fn planets() -> Vec<Body> {
    vec![
        Body { x: 0.0, y: 0.0, z: 0.0, vx: 0.0, vy: 0.0, vz: 0.0, mass: SOLAR_MASS },
        Body { x: 4.84143144246472090e+00, y: -1.16032004402742839e+00, z: -1.03622044471123109e-01,
               vx: 1.66007664274403694e-03 * DAYS, vy: 7.69901118419740425e-03 * DAYS, vz: -6.90460016972063023e-05 * DAYS,
               mass: 9.54791938424326609e-04 * SOLAR_MASS },
        Body { x: 8.34336671824457987e+00, y: 4.12479856412430479e+00, z: -4.03523417114321381e-01,
               vx: -2.76742510726862411e-03 * DAYS, vy: 4.99852801234917238e-03 * DAYS, vz: 2.30417297573763929e-05 * DAYS,
               mass: 2.85885980666130812e-04 * SOLAR_MASS },
        Body { x: 1.28943695621391310e+01, y: -1.51111514016986312e+01, z: -2.23307578892655734e-01,
               vx: 2.96460137564761618e-03 * DAYS, vy: 2.37847173959480950e-03 * DAYS, vz: -2.96589568540237556e-05 * DAYS,
               mass: 4.36624404335156298e-05 * SOLAR_MASS },
        Body { x: 1.53796971148509165e+01, y: -2.59193146099879641e+01, z: 1.79258772950371181e-01,
               vx: 2.68067772490389322e-03 * DAYS, vy: 1.62824170038242295e-03 * DAYS, vz: -9.51592254519715870e-05 * DAYS,
               mass: 5.15138902046611451e-05 * SOLAR_MASS },
    ]
}
fn offset_momentum(b: &mut [Body]) {
    let (mut px, mut py, mut pz) = (0.0, 0.0, 0.0);
    for x in b.iter() { px += x.vx * x.mass; py += x.vy * x.mass; pz += x.vz * x.mass; }
    b[0].vx = -px / SOLAR_MASS; b[0].vy = -py / SOLAR_MASS; b[0].vz = -pz / SOLAR_MASS;
}
fn energy(b: &[Body]) -> f64 {
    let mut e = 0.0;
    for i in 0..b.len() {
        let p = b[i];
        e += 0.5 * p.mass * (p.vx * p.vx + p.vy * p.vy + p.vz * p.vz);
        for j in i + 1..b.len() {
            let c = b[j];
            let (dx, dy, dz) = (p.x - c.x, p.y - c.y, p.z - c.z);
            e -= p.mass * c.mass / (dx * dx + dy * dy + dz * dz).sqrt();
        }
    }
    e
}
fn advance(bodies: &mut [Body], dt: f64) {
    let n = bodies.len();
    for i in 0..n {
        let mut b = bodies[i];
        for j in i + 1..n {
            let dx = b.x - bodies[j].x; let dy = b.y - bodies[j].y; let dz = b.z - bodies[j].z;
            let d2 = dz.mul_add(dz, dy.mul_add(dy, dx * dx));
            let mag = dt / (d2 * d2.sqrt());
            let mj = bodies[j].mass * mag;
            b.vx = (-dx).mul_add(mj, b.vx); b.vy = (-dy).mul_add(mj, b.vy); b.vz = (-dz).mul_add(mj, b.vz);
            let mi = b.mass * mag;
            bodies[j].vx = dx.mul_add(mi, bodies[j].vx); bodies[j].vy = dy.mul_add(mi, bodies[j].vy); bodies[j].vz = dz.mul_add(mi, bodies[j].vz);
        }
        b.x = dt.mul_add(b.vx, b.x); b.y = dt.mul_add(b.vy, b.y); b.z = dt.mul_add(b.vz, b.z);
        bodies[i] = b;
    }
}
fn main() {
    let n: usize = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(1000);
    let mut b = planets();
    offset_momentum(&mut b);
    println!("{:.9}", energy(&b));
    for _ in 0..n { advance(&mut b, 0.01); }
    println!("{:.9}", energy(&b));
}
