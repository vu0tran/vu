// A String built per line, then measured and dropped.
use std::fmt::Write;

fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).map(|s| s.parse().unwrap()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 300000);
    let mut total: i64 = 0;
    for i in 0..n {
        let mut line = String::new();
        for j in 0..20 {
            write!(line, "f{},", i + j).unwrap();
        }
        total += line.len() as i64;
    }
    println!("{}", total);
}
