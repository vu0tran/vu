// groupby.vu's twin: per key the count, the total and the largest amount, each in a map of its own.
use std::collections::HashMap;
use std::io::Read;
use std::time::Instant;

fn main() {
    let mut text = String::new();
    std::io::stdin().read_to_string(&mut text).unwrap();
    let t0 = Instant::now();
    let mut cnt: HashMap<String, i64> = HashMap::new();
    let mut tot: HashMap<String, i64> = HashMap::new();
    let mut top: HashMap<String, i64> = HashMap::new();
    for line in text.split('\n') {
        let Some((k, v)) = line.split_once('\t') else { continue };
        let v: i64 = v.parse().unwrap_or(0);
        match cnt.get_mut(k) {
            Some(c) => *c += 1,
            None => { cnt.insert(k.to_string(), 1); }
        }
        match tot.get_mut(k) {
            Some(t) => *t += v,
            None => { tot.insert(k.to_string(), v); }
        }
        if v > top.get(k).copied().unwrap_or(0) {
            top.insert(k.to_string(), v);
        }
    }
    let mut sum: i64 = 0;
    let mut best = String::new();
    let mut bestv: i64 = -1;
    for (k, &c) in &cnt {
        let t = tot[k];
        sum = sum.wrapping_add(c.wrapping_mul(1000003).wrapping_add(t.wrapping_mul(31)).wrapping_add(top[k]));
        if t > bestv || (t == bestv && k.as_str() < best.as_str()) {
            bestv = t;
            best = k.clone();
        }
    }
    eprintln!("timed {:.3} s", t0.elapsed().as_secs_f64());
    println!("{} {} {} {}", cnt.len(), sum, best, bestv);
}
