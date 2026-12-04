// render: the path tracer of examples/render.vu in Rust, the same algorithm and the same operations
// in the same order. Rows run on std threads (one shared row counter, as OpenMP's dynamic schedule).
//   rustc -C opt-level=3 -C target-cpu=native -C codegen-units=1 rd.rs   (THREADS=n: n threads)
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};

const PI: f64 = 3.141592653589793;
const EPS: f64 = 0.0001;
const MAX_DEPTH: i32 = 12;
const LX0: f64 = 0.35;
const LZ0: f64 = -0.65;
const LW: f64 = 0.3;
const LE: f64 = 14.0;
const MIRROR: i32 = 1;

#[derive(Clone, Copy)]
struct V { x: f64, y: f64, z: f64 }
#[inline(always)] fn v3(x: f64, y: f64, z: f64) -> V { V { x, y, z } }
#[inline(always)] fn add(a: V, b: V) -> V { v3(a.x + b.x, a.y + b.y, a.z + b.z) }
#[inline(always)] fn sub(a: V, b: V) -> V { v3(a.x - b.x, a.y - b.y, a.z - b.z) }
#[inline(always)] fn scale(a: V, s: f64) -> V { v3(a.x * s, a.y * s, a.z * s) }
#[inline(always)] fn mul(a: V, b: V) -> V { v3(a.x * b.x, a.y * b.y, a.z * b.z) }
#[inline(always)] fn dot(a: V, b: V) -> f64 { a.x * b.x + a.y * b.y + a.z * b.z }
#[inline(always)] fn unit(a: V) -> V { scale(a, 1.0 / dot(a, a).sqrt()) }

#[derive(Clone, Copy)]
struct Ball { cx: f64, cy: f64, cz: f64, r2: f64 }
#[derive(Clone, Copy)]
struct Look { cr: f64, cg: f64, cb: f64, mat: i32 }

#[inline(always)]
fn rnd(s: &mut u64) -> f64 {
    *s = s.wrapping_add(0x9E3779B97F4A7C15);
    let mut z = *s;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
    z ^= z >> 31;
    (z >> 11) as f64 * (1.0 / 9007199254740992.0)
}

fn seed(i: u64) -> u64 {
    let mut z = i.wrapping_mul(0x9E3779B97F4A7C15);
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
    z ^ (z >> 31)
}

fn scene(ss: &mut Vec<Ball>, looks: &mut Vec<Look>) {
    ss.push(Ball { cx: 0.28, cy: 0.2, cz: -0.62, r2: 0.04 });
    looks.push(Look { cr: 0.95, cg: 0.95, cb: 0.95, mat: MIRROR });
    ss.push(Ball { cx: 0.72, cy: 0.2, cz: -0.36, r2: 0.04 });
    looks.push(Look { cr: 0.95, cg: 0.95, cb: 0.95, mat: 2 });
    for i in 0..8 {
        for j in 0..8 {
            let x = 0.08 + i as f64 * 0.12;
            let z = -0.92 + j as f64 * 0.12;
            let r = 0.035;
            let (ax, az, bx, bz) = (x - 0.28, z + 0.62, x - 0.72, z + 0.36);
            if ax * ax + az * az >= 0.0625 && bx * bx + bz * bz >= 0.0625 {
                let c = (i * 8 + j) % 6;
                ss.push(Ball { cx: x, cy: r, cz: z, r2: r * r });
                looks.push(Look { cr: 0.2 + 0.12 * c as f64, cg: 0.85 - 0.11 * c as f64, cb: 0.3 + 0.1 * ((c * 5) % 6) as f64, mat: 0 });
            }
        }
    }
}

#[inline(always)]
fn nearest(ss: &[Ball], o: V, d: V, tmax: f64, tt: &mut f64) -> i32 {
    let mut best = -1;
    let mut tb = tmax;
    for (k, s) in ss.iter().enumerate() {
        let (ox, oy, oz) = (o.x - s.cx, o.y - s.cy, o.z - s.cz);
        let b = ox * d.x + oy * d.y + oz * d.z;
        let c = ox * ox + oy * oy + oz * oz - s.r2;
        let disc = b * b - c;
        if disc > 0.0 {
            let sq = disc.sqrt();
            let mut t = -b - sq;
            if t <= EPS { t = -b + sq; }
            if t > EPS && t < tb { tb = t; best = k as i32; }
        }
    }
    *tt = tb;
    best
}

#[inline(always)]
fn blocked(ss: &[Ball], o: V, d: V, dist: f64) -> bool {
    for s in ss {
        let (ox, oy, oz) = (o.x - s.cx, o.y - s.cy, o.z - s.cz);
        let b = ox * d.x + oy * d.y + oz * d.z;
        let c = ox * ox + oy * oy + oz * oz - s.r2;
        let disc = b * b - c;
        if disc > 0.0 {
            let sq = disc.sqrt();
            let (t0, t1) = (-b - sq, -b + sq);
            if (t0 > EPS && t0 < dist) || (t1 > EPS && t1 < dist) { return true; }
        }
    }
    false
}

#[inline(always)]
fn bounce(n: V, s: &mut u64) -> V {
    let (mut a, mut b);
    loop {
        a = rnd(s) * 2.0 - 1.0;
        b = rnd(s) * 2.0 - 1.0;
        if a * a + b * b < 1.0 { break; }
    }
    let h = (1.0 - a * a - b * b).sqrt();
    let sign = if n.z < 0.0 { -1.0 } else { 1.0 };
    let p = -1.0 / (sign + n.z);
    let q = n.x * n.y * p;
    let t1 = v3(1.0 + sign * n.x * n.x * p, sign * q, -sign * n.x);
    let t2 = v3(q, sign + n.y * n.y * p, -n.y);
    add(add(scale(t1, a), scale(t2, b)), scale(n, h))
}

fn radiance(ss: &[Ball], looks: &[Look], o0: V, d0: V, s: &mut u64) -> V {
    let (mut o, mut d) = (o0, d0);
    let mut thr = v3(1.0, 1.0, 1.0);
    let mut col = v3(0.0, 0.0, 0.0);
    let mut specular = true;
    for depth in 0..MAX_DEPTH {
        let mut tw = 1.0e30;
        let mut wall = -1;
        if d.x > 0.0 { tw = (1.0 - o.x) / d.x; wall = 0; }
        else if d.x < 0.0 { tw = -o.x / d.x; wall = 1; }
        if d.y > 0.0 { let t = (1.0 - o.y) / d.y; if t < tw { tw = t; wall = 2; } }
        else if d.y < 0.0 { let t = -o.y / d.y; if t < tw { tw = t; wall = 3; } }
        if d.z < 0.0 { let t = (-1.0 - o.z) / d.z; if t < tw { tw = t; wall = 4; } }
        else if d.z > 0.0 { let t = -o.z / d.z; if t < tw { tw = t; wall = 5; } }
        let mut ts = 0.0;
        let k = nearest(ss, o, d, tw, &mut ts);
        let mut n = v3(0.0, 0.0, 0.0);
        let mut alb = v3(0.75, 0.75, 0.75);
        let mut mat = 0;
        let p;
        if k >= 0 {
            let b = ss[k as usize];
            p = add(o, scale(d, ts));
            n = scale(v3(p.x - b.cx, p.y - b.cy, p.z - b.cz), 1.0 / b.r2.sqrt());
            let l = looks[k as usize];
            alb = v3(l.cr, l.cg, l.cb);
            mat = l.mat;
        } else {
            if wall == 5 { break; }
            p = add(o, scale(d, tw));
            if wall == 0 { n = v3(-1.0, 0.0, 0.0); alb = v3(0.25, 0.75, 0.25); }
            else if wall == 1 { n = v3(1.0, 0.0, 0.0); alb = v3(0.75, 0.25, 0.25); }
            else if wall == 2 {
                n = v3(0.0, -1.0, 0.0);
                if p.x > LX0 && p.x < LX0 + LW && p.z > LZ0 && p.z < LZ0 + LW {
                    if specular { col = add(col, scale(thr, LE)); }
                    break;
                }
            } else if wall == 3 { n = v3(0.0, 1.0, 0.0); }
            else { n = v3(0.0, 0.0, 1.0); }
        }
        if mat == 0 {
            if dot(n, d) > 0.0 { n = scale(n, -1.0); }
            let lx = LX0 + rnd(s) * LW;
            let lz = LZ0 + rnd(s) * LW;
            let w = sub(v3(lx, 1.0, lz), p);
            let dist2 = dot(w, w);
            let dist = dist2.sqrt();
            let wn = scale(w, 1.0 / dist);
            let (cs, cl) = (dot(n, wn), wn.y);
            if cs > 0.0 && cl > 0.0 && !blocked(ss, p, wn, dist) {
                let g = LE * cs * cl * (LW * LW) / (PI * dist2);
                col = add(col, scale(mul(thr, alb), g));
            }
            thr = mul(thr, alb);
            d = bounce(n, s);
            specular = false;
        } else if mat == MIRROR {
            d = sub(d, scale(n, 2.0 * dot(n, d)));
            thr = mul(thr, alb);
            specular = true;
        } else {
            let into = dot(n, d) < 0.0;
            let (mut nl, mut eta) = (n, 1.0 / 1.5);
            if !into { nl = scale(n, -1.0); eta = 1.5; }
            let ddn = dot(d, nl);
            let cos2t = 1.0 - eta * eta * (1.0 - ddn * ddn);
            let refl = sub(d, scale(nl, 2.0 * ddn));
            if cos2t < 0.0 { d = refl; } else {
                let tdir = unit(sub(scale(d, eta), scale(nl, ddn * eta + cos2t.sqrt())));
                let mut c = 1.0 + ddn;
                if !into { c = 1.0 - dot(tdir, n); }
                let r0 = 0.04;
                let re = r0 + (1.0 - r0) * c * c * c * c * c;
                let pr = 0.25 + 0.5 * re;
                if rnd(s) < pr { d = refl; thr = scale(thr, re / pr); }
                else { d = tdir; thr = scale(thr, (1.0 - re) / (1.0 - pr)); }
            }
            thr = mul(thr, alb);
            specular = true;
        }
        o = p;
        if depth >= 3 {
            let q = thr.x.max(thr.y.max(thr.z)).min(0.95);
            if rnd(s) >= q { break; }
            thr = scale(thr, 1.0 / q);
        }
    }
    col
}

fn tone(v: f64) -> u8 {
    let c = v.max(0.0).min(1.0);
    (c.sqrt() * 255.0 + 0.5) as i64 as u8
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let size: usize = a.get(1).map_or(256, |s| s.parse().unwrap());
    let spp: usize = a.get(2).map_or(16, |s| s.parse().unwrap());
    let (mut ss, mut looks) = (Vec::new(), Vec::new());
    scene(&mut ss, &mut looks);
    let eye = v3(0.5, 0.5, 1.6);
    let fov = 0.66;
    let threads: usize = std::env::var("THREADS").ok().and_then(|s| s.parse().ok())
        .unwrap_or_else(|| std::thread::available_parallelism().map_or(1, |n| n.get()));
    let mut img = vec![0u8; size * size * 3];
    let next = AtomicUsize::new(0);
    let rows: Vec<&mut [u8]> = img.chunks_mut(size * 3).collect();
    let rows: Vec<std::sync::Mutex<&mut [u8]>> = rows.into_iter().map(std::sync::Mutex::new).collect();
    std::thread::scope(|sc| {
        for _ in 0..threads {
            sc.spawn(|| loop {
                let y = next.fetch_add(1, Ordering::Relaxed);
                if y >= size { break; }
                let mut row = rows[y].lock().unwrap();
                for x in 0..size {
                    let mut s = seed((y * size + x + 1) as u64);
                    let mut acc = v3(0.0, 0.0, 0.0);
                    for _ in 0..spp {
                        let u = (x as f64 + rnd(&mut s)) / size as f64 - 0.5;
                        let v = 0.5 - (y as f64 + rnd(&mut s)) / size as f64;
                        let d = unit(v3(u * fov, v * fov, -1.0));
                        let t = -eye.z / d.z;
                        let o = add(eye, scale(d, t));
                        if o.x > 0.0 && o.x < 1.0 && o.y > 0.0 && o.y < 1.0 {
                            acc = add(acc, radiance(&ss, &looks, o, d, &mut s));
                        }
                    }
                    let inv = 1.0 / spp as f64;
                    row[x * 3] = tone(acc.x * inv);
                    row[x * 3 + 1] = tone(acc.y * inv);
                    row[x * 3 + 2] = tone(acc.z * inv);
                }
            });
        }
    });
    let out = std::io::stdout();
    let mut w = out.lock();
    write!(w, "P6\n{} {}\n255\n", size, size).unwrap();
    w.write_all(&img).unwrap();
}
