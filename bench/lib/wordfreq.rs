// wordfreq: count the words of a text file (lowercased, commas stripped) in a HashMap, then list
// the most common.
use std::collections::HashMap;
use std::io::Write;

fn main() {
    let path = std::env::args().nth(1).unwrap_or("words.txt".to_string());
    let text = std::fs::read_to_string(path).unwrap();
    let mut counts: HashMap<String, i64> = HashMap::new();
    let mut total = 0i64;
    for w in text.split_ascii_whitespace() {
        let low = w.to_lowercase();
        let k = low.trim_matches(',');
        if let Some(c) = counts.get_mut(k) {
            *c += 1;
        } else {
            counts.insert(k.to_string(), 1);
        }
        total += 1;
    }
    let mut list: Vec<(&String, i64)> = counts.iter().map(|(k, v)| (k, *v)).collect();
    list.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(b.0)));
    let out = std::io::stdout();
    let mut out = std::io::BufWriter::new(out.lock());
    writeln!(out, "{} words, {} distinct", total, counts.len()).unwrap();
    for e in list.iter().take(15) {
        writeln!(out, "{} {}", e.0, e.1).unwrap();
    }
    let mut h: i64 = 0;
    for e in &list {
        h = h.wrapping_mul(31).wrapping_add(e.1);
    }
    writeln!(out, "checksum {}", h).unwrap();
}
