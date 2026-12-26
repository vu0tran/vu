// Fills a letter template from a map of values, once per customer.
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

fn render(tpl: &str, vals: &HashMap<&str, String>) -> String {
    let mut out = String::new();
    let mut pos = 0;
    while let Some(a) = tpl[pos..].find('$').map(|x| x + pos) {
        let Some(b) = tpl[a + 1..].find('$').map(|x| x + a + 1) else { break };
        out.push_str(&tpl[pos..a]);
        out.push_str(vals.get(&tpl[a + 1..b]).map_or("?", |s| s.as_str()));
        pos = b + 1;
    }
    out.push_str(&tpl[pos..]);
    out
}

fn main() {
    let mut seed = 17;
    let tpl = "Dear $name$, order $id$ of $qty$ x $item$ ships to $city$ on day $day$. Thanks, $name$! ($missing$)";
    let mut bytes = 0;
    let mut check = 0i64;
    for i in 0..120000 {
        let mut vals: HashMap<&str, String> = HashMap::new();
        vals.insert("name", word(rnd(&mut seed, 512)));
        vals.insert("id", i.to_string());
        vals.insert("qty", (1 + rnd(&mut seed, 9)).to_string());
        vals.insert("item", word(rnd(&mut seed, 64)));
        vals.insert("city", word(rnd(&mut seed, 128)) + "ville");
        vals.insert("day", (1 + rnd(&mut seed, 365)).to_string());
        let s = render(tpl, &vals);
        bytes += s.len();
        check = (check * 31 + s.as_bytes()[s.len() / 2] as i64) % 1000000007;
    }
    println!("{bytes} {check}");
}
