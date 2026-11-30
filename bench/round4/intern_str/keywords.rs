// keywords.vu's twin: each word checked against 16 keywords in a const array.
use std::io::Read;
use std::time::Instant;

const KW: [&str; 16] = ["if", "else", "for", "while", "fn", "let", "var", "return", "match", "type", "in", "and", "or", "not", "break", "continue"];

fn main() {
    let mut text = String::new();
    std::io::stdin().read_to_string(&mut text).unwrap();
    let t0 = Instant::now();
    let mut n: i64 = 0;
    let mut h: i64 = 0;
    for line in text.split('\n') {
        for w in line.split(' ') {
            if KW.contains(&w) {
                n += 1;
                h = h.wrapping_mul(31).wrapping_add(w.len() as i64);
            }
        }
    }
    eprintln!("timed {:.3} s", t0.elapsed().as_secs_f64());
    println!("{} {}", n, h);
}
