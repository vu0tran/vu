// vocab.vu's twin: each word's count, its first and its last position, in three maps.
use std::collections::HashMap;
use std::io::Read;
use std::time::Instant;

fn main() {
    let mut text = String::new();
    std::io::stdin().read_to_string(&mut text).unwrap();
    let t0 = Instant::now();
    let mut cnt: HashMap<String, i64> = HashMap::new();
    let mut first: HashMap<String, i64> = HashMap::new();
    let mut last: HashMap<String, i64> = HashMap::new();
    let mut pos: i64 = 0;
    for line in text.split('\n') {
        for w in line.split(' ') {
            if w.is_empty() {
                continue;
            }
            if first.contains_key(w) {
                last.insert(w.to_string(), pos);
            } else {
                first.insert(w.to_string(), pos);
            }
            match cnt.get_mut(w) {
                Some(c) => *c += 1,
                None => { cnt.insert(w.to_string(), 1); }
            }
            pos += 1;
        }
    }
    let (mut a, mut b): (i64, i64) = (0, 0);
    for (w, &c) in &cnt {
        a = a.wrapping_add(c.wrapping_mul(first[w] + 1));
        b = b.wrapping_add(last.get(w).copied().unwrap_or(first[w]).wrapping_mul(c));
    }
    eprintln!("timed {:.3} s", t0.elapsed().as_secs_f64());
    println!("{} {} {} {}", cnt.len(), pos, a, b);
}
