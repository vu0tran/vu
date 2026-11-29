// The fastest Rust with std we wrote: hot/cold split by hand (x and y in Vecs of their own, the other
// 14 fields in a Vec of a cold struct), as the Vu compiler chooses for this program.
#[derive(Clone, Copy)]
struct Cold { a: f64, b: f64, c: f64, d: f64, e: f64, f: f64, g: f64, h: f64, i: f64, j: f64, k: f64, l: f64, m: f64, n: f64 }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(500000);
    let steps: usize = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(400);
    let (mut xs, mut ys, mut cs) = (Vec::new(), Vec::new(), Vec::new());
    for t in 0..n {
        let v = (t % 1000) as f64 * 0.001;
        xs.push(v);
        ys.push(1.0 - v);
        cs.push(Cold { a: v, b: v, c: v, d: v, e: v, f: v, g: v, h: v, i: v, j: v, k: v, l: v, m: v, n: v });
    }
    let mut total = 0.0;
    for s in 0..steps {
        for (x, y) in xs.iter_mut().zip(&ys) { *x += y * 0.01; }
        if s % 8 == 0 {
            let mut sum = 0.0;
            for ((x, y), r) in xs.iter().zip(&ys).zip(&cs) {
                sum += x + y + r.a + r.b + r.c + r.d + r.e + r.f + r.g + r.h + r.i + r.j + r.k + r.l + r.m + r.n;
            }
            total += sum;
        }
    }
    println!("{:.4}", total);
}
