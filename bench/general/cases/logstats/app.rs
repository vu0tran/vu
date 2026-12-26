// Builds log lines, parses each back, and totals time and errors per service.
use std::collections::HashMap;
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

#[derive(Default)]
struct Stat {
    n: i64,
    ms: i64,
    errors: i64,
}

fn main() {
    let mut seed = 7;
    let levels = ["INFO", "INFO", "INFO", "WARN", "ERROR"];
    let mut stats: HashMap<String, Stat> = HashMap::new();
    for i in 0..200000i64 {
        let svc = format!("svc-{}", word(rnd(&mut seed, 40)));
        let lv = rnd(&mut seed, 5) as usize;
        let line = format!("{} {} {} took {}ms", 1700000000 + i, levels[lv], svc, rnd(&mut seed, 900));
        let p: Vec<&str> = line.split_whitespace().collect();
        let ms: i64 = p[4][..p[4].len() - 2].parse().unwrap();
        if !stats.contains_key(p[2]) {
            stats.insert(p[2].to_string(), Stat::default());
        }
        let s = stats.get_mut(p[2]).unwrap();
        s.n += 1;
        s.ms += ms;
        if p[1] == "ERROR" {
            s.errors += 1;
        }
    }
    let mut names: Vec<&String> = stats.keys().collect();
    names.sort();
    for k in names {
        let s = &stats[k];
        println!("{} {} {} {}", k, s.n, s.ms, s.errors);
    }
}
