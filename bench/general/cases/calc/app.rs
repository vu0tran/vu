// Builds arithmetic expressions as text and evaluates each, byte by byte.
use std::fmt::Write;
fn rnd(s: &mut i64, n: i64) -> i64 {
    *s = (*s * 1103515245 + 12345) % 2147483648;
    (*s / 65536) % n
}

fn word(k: i64) -> String {
    const SYL: [&str; 8] = ["ka", "to", "mi", "ra", "ne", "su", "lo", "vi"];
    let mut w = String::new();
    let mut x = k;
    for _ in 0..3 {
        w.push_str(SYL[(x % 8) as usize]);
        x /= 8;
    }
    w
}

fn eval(e: &str) -> i64 {
    let (mut total, mut term, mut num, mut sign) = (0i64, 1i64, 0i64, 1i64);
    for &c in e.as_bytes() {
        if c.is_ascii_digit() {
            num = num * 10 + c as i64 - 48;
        } else if c == b'*' {
            term = term * num % 1000003;
            num = 0;
        } else {
            total += sign * (term * num % 1000003);
            term = 1;
            num = 0;
            sign = if c == b'+' { 1 } else { -1 };
        }
    }
    total + sign * (term * num % 1000003)
}

fn main() {
    let mut seed = 3;
    let ops = ["+", "-", "*"];
    let mut sum = 0;
    let mut bytes = 0;
    for _ in 0..150000 {
        let mut e = format!("{}", 1 + rnd(&mut seed, 999));
        let terms = 2 + rnd(&mut seed, 6);
        for _ in 0..terms {
            let op = rnd(&mut seed, 3) as usize;
            write!(e, "{}{}", ops[op], 1 + rnd(&mut seed, 999)).unwrap();
        }
        sum = (sum + eval(&e)) % 1000000007;
        bytes += e.len();
    }
    println!("{sum} {bytes}");
}
