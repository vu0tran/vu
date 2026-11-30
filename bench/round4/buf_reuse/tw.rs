// A Vec<String> per pass: a line's fields copied out and kept for the pass, then dropped.
use std::fmt::Write;

fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).map(|s| s.parse().unwrap()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 300000);
    let mut lines: Vec<String> = Vec::new();
    for i in 0..100 {
        let mut l = String::new();
        for j in 0..(i % 13) + 3 {
            write!(l, "w{} ", i * j % 97).unwrap();
        }
        lines.push(l);
    }
    let mut total: i64 = 0;
    for i in 0..n {
        let line = lines[(i % 100) as usize].as_bytes();
        let mut words: Vec<String> = Vec::new();
        let mut start = 0;
        for j in 0..line.len() {
            if line[j] == b' ' {
                if j > start {
                    words.push(String::from_utf8(line[start..j].to_vec()).unwrap());
                }
                start = j + 1;
            }
        }
        let mut longest = 0;
        for w in &words {
            if w.len() > longest {
                longest = w.len();
            }
        }
        total += words.len() as i64 * 10 + longest as i64;
    }
    println!("{}", total);
}
