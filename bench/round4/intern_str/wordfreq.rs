// wordfreq.vu's twin: a word count, one lookup per word.
use std::collections::HashMap;
use std::io::Read;
use std::time::Instant;

fn main() {
    let mut text = String::new();
    std::io::stdin().read_to_string(&mut text).unwrap();
    let t0 = Instant::now();
    let mut cnt: HashMap<String, i64> = HashMap::new();
    for line in text.split('\n') {
        for w in line.split(' ') {
            if w.is_empty() {
                continue;
            }
            match cnt.get_mut(w) {
                Some(c) => *c += 1,
                None => { cnt.insert(w.to_string(), 1); }
            }
        }
    }
    let mut h: i64 = 0;
    for (w, &c) in &cnt {
        h = h.wrapping_add(c.wrapping_mul(w.len() as i64 + 7));
    }
    eprintln!("timed {:.3} s", t0.elapsed().as_secs_f64());
    println!("{} {}", cnt.len(), h);
}
