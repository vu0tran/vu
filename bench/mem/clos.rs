// Twin of clos.vu: Vec<Box<dyn Fn(i64) -> i64>>.
fn adder(n: i64, m: i64) -> Box<dyn Fn(i64) -> i64> { Box::new(move |x| (x * n + m) % 1000003) }

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(200000);
    let rounds: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(20);
    let mut total = 0i64;
    for r in 0..rounds {
        let mut fs: Vec<Box<dyn Fn(i64) -> i64>> = Vec::new();
        for i in 0..n { fs.push(adder(i % 97 + r, i)); }
        for i in 0..n { total = (total + fs[i as usize](i)) % 1000000007; }
    }
    println!("{}", total);
}
