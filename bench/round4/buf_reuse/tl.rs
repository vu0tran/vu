// A temporary Vec<i64> per pass, grown by push (a filter), read, dropped at the end of the pass.
fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).map(|s| s.parse().unwrap()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 200000);
    let k = arg(2, 300);
    let mut total: i64 = 0;
    for i in 0..n {
        let mut xs: Vec<i64> = Vec::new();
        for j in 0..k {
            let v = (i * 7 + j * 13) % 17;
            if v != 3 {
                xs.push(v);
            }
        }
        let mut s = 0;
        for x in &xs {
            s += x;
        }
        total += s % 1000 + xs.len() as i64;
    }
    println!("{}", total);
}
