// Orders named packages so each comes after what it depends on (names mapped to ids).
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

fn main() {
    let mut seed = 13;
    let n = 100000usize;
    let names: Vec<String> = (0..n).map(|i| format!("pkg-{}-{}", word((i % 512) as i64), i)).collect();
    let ids: HashMap<&str, usize> = names.iter().enumerate().map(|(i, s)| (s.as_str(), i)).collect();
    let mut head = vec![-1i64; n];
    let mut indeg = vec![0i64; n];
    let mut to: Vec<usize> = Vec::new();
    let mut nxt: Vec<i64> = Vec::new();
    for i in 1..n {
        let wants = 1 + rnd(&mut seed, 3);
        for _ in 0..wants {
            let pick = rnd(&mut seed, i as i64) as usize;
            let dep = ids[names[pick].as_str()];
            to.push(i);
            nxt.push(head[dep]);
            head[dep] = to.len() as i64 - 1;
            indeg[i] += 1;
        }
    }
    let mut queue: Vec<usize> = (0..n).filter(|&i| indeg[i] == 0).collect();
    let mut at = 0;
    let mut check = 0i64;
    while at < queue.len() {
        let u = queue[at];
        at += 1;
        check = (check * 31 + names[u].len() as i64 + u as i64) % 1000000007;
        let mut e = head[u];
        while e >= 0 {
            let v = to[e as usize];
            indeg[v] -= 1;
            if indeg[v] == 0 {
                queue.push(v);
            }
            e = nxt[e as usize];
        }
    }
    println!("{} ordered, {} edges, {}", queue.len(), to.len(), check);
}
