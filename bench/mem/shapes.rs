// Twin of shapes.vu: Vec<Box<dyn Shape>>.
trait Shape { fn area(&self) -> f64; fn grow(&mut self, k: f64); }
struct Circle { r: f64 }
struct Rect { w: f64, h: f64 }
struct Tri { a: f64, b: f64, c: f64 }
impl Shape for Circle { fn area(&self) -> f64 { 3.0 * self.r * self.r } fn grow(&mut self, k: f64) { self.r *= k; } }
impl Shape for Rect { fn area(&self) -> f64 { self.w * self.h } fn grow(&mut self, k: f64) { self.w *= k; self.h *= k; } }
impl Shape for Tri { fn area(&self) -> f64 { (self.a + self.b + self.c) * 0.25 } fn grow(&mut self, k: f64) { self.a *= k; } }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(100000);
    let rounds: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(40);
    let mut total = 0.0;
    for r in 0..rounds {
        let mut shapes: Vec<Box<dyn Shape>> = Vec::new();
        for i in 0..n {
            let k = (i * 7 + r) % 3;
            if k == 0 { shapes.push(Box::new(Circle { r: (i % 10) as f64 })); }
            else if k == 1 { shapes.push(Box::new(Rect { w: (i % 5) as f64, h: 2.0 })); }
            else { shapes.push(Box::new(Tri { a: 1.0, b: 2.0, c: (i % 3) as f64 })); }
        }
        for s in shapes.iter_mut() { s.grow(1.5); }
        for s in &shapes { total += s.area(); }
    }
    println!("{:.1}", total);
}
