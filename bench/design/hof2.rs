// Idiomatic Rust: the same generic higher-order functions over a Vec of structs (monomorphized
// for each closure, as rustc always does).
#[derive(Clone, Copy)]
struct Item { id: i64, price: i64, qty: i64, cat: i64 }

fn count_if<T: Copy>(xs: &[T], p: impl Fn(&T) -> bool) -> i64 {
    let mut n = 0;
    for x in xs { if p(x) { n += 1; } }
    n
}

fn sum_by<T: Copy>(xs: &[T], f: impl Fn(&T) -> i64) -> i64 {
    let mut s = 0;
    for x in xs { s += f(x); }
    s
}

fn best_by<T: Copy>(xs: &[T], better: impl Fn(&T, &T) -> bool) -> i64 {
    let mut b = 0;
    for i in 1..xs.len() { if better(&xs[i], &xs[b]) { b = i; } }
    b as i64
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(200000);
    let reps: i64 = a.get(2).map(|s| s.parse().unwrap()).unwrap_or(200);
    let mut items: Vec<Item> = Vec::new();
    let mut seed: u64 = 12345;
    for i in 0..n {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let r = (seed >> 20) as i64;
        items.push(Item { id: i, price: r % 1000, qty: (r >> 10) % 50, cat: (r >> 16) % 8 });
    }
    let mut total: i64 = 0;
    for r in 0..reps {
        let c = r % 8;
        total += count_if(&items, |it| it.cat == c);
        total += count_if(&items, |it| it.price > 500 && it.qty < 10);
        total += sum_by(&items, |it| it.price * it.qty) % 1000;
        total += sum_by(&items, |it| it.qty) % 1000;
        total += best_by(&items, |a, b| a.price * a.qty > b.price * b.qty);
        total += best_by(&items, |a, b| a.qty < b.qty);
        total = total % 1000000007;
    }
    std::hint::black_box(items[0].id);
    println!("{}", total);
}
