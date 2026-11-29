// numfmt: print N lines of formatted numbers: integers (plain, padded, hex), floats with a
// precision and as their shortest text, and a String built from to_string() pieces.
use std::io::Write;

fn main() {
    let n: i64 = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(2000000);
    let out = std::io::stdout();
    let mut out = std::io::BufWriter::new(out.lock());
    let mut acc = 0usize;
    for i in 0..n {
        let big = i.wrapping_mul(2654435761) % 1000000007 - 500000000;
        let x = i as f64 / 7.0;
        let y = big as f64 * 0.001;
        writeln!(out, "{} {} {:8} {:x} {:.3} {}", i, big, i, i, x, y).unwrap();
        let s = format!("{},", i) + &format!("{}", y);
        acc += s.len();
    }
    writeln!(out, "{}", acc).unwrap();
}
