// Twin of rays.vu: the nearest hit as an Option<Hit>.
#[derive(Clone, Copy)] struct V3 { x: f64, y: f64, z: f64 }
struct Sphere { c: V3, r: f64, shade: f64 }
#[derive(Clone, Copy)] struct Hit { t: f64, shade: f64, n: V3 }

fn sub(a: V3, b: V3) -> V3 { V3 { x: a.x - b.x, y: a.y - b.y, z: a.z - b.z } }
fn dot(a: V3, b: V3) -> f64 { a.x * b.x + a.y * b.y + a.z * b.z }

fn hit(s: &Sphere, o: V3, d: V3) -> Option<Hit> {
    let oc = sub(o, s.c);
    let b = dot(oc, d);
    let c = dot(oc, oc) - s.r * s.r;
    let disc = b * b - c;
    if disc < 0.0 { return None; }
    let t = -b - disc.sqrt();
    if t < 0.001 { return None; }
    let p = V3 { x: o.x + d.x * t, y: o.y + d.y * t, z: o.z + d.z * t };
    Some(Hit { t, shade: s.shade, n: sub(p, s.c) })
}

fn nearest(ss: &[Sphere], o: V3, d: V3) -> Option<Hit> {
    let mut best: Option<Hit> = None;
    let mut bt = 1e30;
    for s in ss {
        if let Some(h) = hit(s, o, d) {
            if h.t < bt { bt = h.t; best = Some(Hit { t: h.t, shade: h.shade, n: h.n }); }
        }
    }
    best
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let w: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(800);
    let h: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(600);
    let mut ss = Vec::new();
    for i in 0..40 {
        let fi = i as f64;
        ss.push(Sphere { c: V3 { x: ((i * 37) % 20) as f64 - 10.0, y: ((i * 17) % 14) as f64 - 7.0, z: 20.0 + ((i * 13) % 15) as f64 }, r: 1.0 + (i % 3) as f64, shade: fi / 40.0 });
    }
    let mut total = 0.0;
    let mut hits = 0i64;
    let o = V3 { x: 0.0, y: 0.0, z: 0.0 };
    for y in 0..h {
        for x in 0..w {
            let dx = (x as f64 - w as f64 / 2.0) / w as f64;
            let dy = (y as f64 - h as f64 / 2.0) / w as f64;
            let len = (dx * dx + dy * dy + 1.0).sqrt();
            let d = V3 { x: dx / len, y: dy / len, z: 1.0 / len };
            if let Some(hv) = nearest(&ss, o, d) {
                hits += 1;
                total += hv.shade * hv.n.z / (1.0 + hv.t);
            }
        }
    }
    println!("{} {:.6}", hits, total);
}
