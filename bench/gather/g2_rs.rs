// Twin of g2.vu (and, with G2A=1 in the environment, of g2a.vu: a String field, N 4M by default):
// a Vec of structs read through a Vec of ids, as idiomatic Rust (iterators, checked indexing).
use std::time::Instant;
#[allow(dead_code)]
struct Item { id: i64, price: i64, weight: f64, stock: i64, tag: i64 }
#[allow(dead_code)]
struct ItemA { name: String, price: i64, weight: f64, stock: i64, tag: i64 }
fn lcg(x: i64) -> i64 { (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64 }
fn total(items: &[Item], ids: &[usize]) -> i64 { ids.iter().fold(0i64, |s, &k| s.wrapping_add(items[k].price)) }
fn over(items: &[Item], ids: &[usize], t: i64) -> i64 { ids.iter().filter(|&&k| items[k].stock > t).count() as i64 }
fn total_a(items: &[ItemA], ids: &[usize]) -> i64 { ids.iter().fold(0i64, |s, &k| s.wrapping_add(items[k].price)) }
fn over_a(items: &[ItemA], ids: &[usize], t: i64) -> i64 { ids.iter().filter(|&&k| items[k].stock > t).count() as i64 }
fn main() {
    let env = |k: &str, d: usize| std::env::var(k).ok().and_then(|s| s.parse().ok()).unwrap_or(d);
    let a = env("G2A", 0) == 1;
    let (n, reps) = (env("N", if a { 4000000 } else { 8000000 }), env("REPS", 3));
    let mut items: Vec<Item> = Vec::new();
    let mut items_a: Vec<ItemA> = Vec::new();
    let mut ids: Vec<usize> = Vec::new();
    let mut x: i64 = 12345;
    for i in 0..n as i64 {
        x = lcg(x);
        if a { items_a.push(ItemA { name: String::new(), price: x >> 40, weight: 1.5, stock: (x >> 20) & 1023, tag: i * 3 }); }
        else { items.push(Item { id: i, price: x >> 40, weight: 1.5, stock: (x >> 20) & 1023, tag: i * 3 }); }
        ids.push((((x >> 33) % n as i64 + n as i64) % n as i64) as usize);
    }
    let t0 = Instant::now();
    let mut s: i64 = 0;
    for _ in 0..reps {
        if a {
            s = s.wrapping_add(total_a(&items_a, &ids));
            s = s.wrapping_add(over_a(&items_a, &ids, 511));
        } else {
            s = s.wrapping_add(total(&items, &ids));
            s = s.wrapping_add(over(&items, &ids, 511));
        }
    }
    eprintln!("lookup loop {:.3} s", t0.elapsed().as_secs_f64());
    println!("{}", s);
}
