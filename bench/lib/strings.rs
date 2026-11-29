// strings: build strings with format! and push_str, join them, split them back, parse, search,
// replace and trim. N items, three rounds.
use std::io::Write;

fn main() {
    let n: i64 = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(300000);
    let out = std::io::stdout();
    let mut out = std::io::BufWriter::new(out.lock());
    let mut check: i64 = 0;
    for round in 0..3 {
        let mut parts: Vec<String> = Vec::new();
        for i in 0..n {
            parts.push(format!("key{}={}", i, i * 7 + round));
        }
        let joined = parts.join(";");
        let mut total: i64 = 0;
        for p in joined.split(';') {
            let eq = p.find('=').unwrap();
            total += p[eq + 1..].parse::<i64>().unwrap_or(0);
        }
        let mut built = String::new();
        for p in &parts {
            built.push('<');
            built.push_str(p);
            built.push_str("> ");
        }
        let replaced = built.replace('=', ": ");
        let mut hits = 0i64;
        for w in replaced.split_ascii_whitespace() {
            let t = w.trim_matches(|c| c == '<' || c == '>' || c == ':');
            if t.starts_with("key1") && t.ends_with('7') {
                hits += 1;
            }
        }
        let count = built.matches("=1").count() as i64;
        check = check
            .wrapping_mul(31)
            .wrapping_add(total)
            .wrapping_add(hits)
            .wrapping_add(replaced.len() as i64)
            .wrapping_add(count);
        writeln!(out, "round {}: total {}, hits {}, {} {} {}", round, total, hits, joined.len(), built.len(), replaced.len()).unwrap();
    }
    writeln!(out, "check {}", check).unwrap();
}
