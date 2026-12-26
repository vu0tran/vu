fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let mut base: Vec<(i64, i64)> = Vec::new();
    for block in a[1..].chunks(2 * a[0] as usize) {
        let mut map = std::collections::HashMap::new();
        for row in block.chunks_exact(2) {
            map.insert(row[0], row[1]);
        }
        let mut delta: Vec<_> = map.into_iter().collect();
        delta.sort_by_key(|x| x.0);
        let (mut i, mut j, mut total) = (0, 0, 0);
        let mut merged = Vec::new();
        while i < base.len() || j < delta.len() {
            let (k, v) = if j == delta.len() || (i < base.len() && base[i].0 < delta[j].0) {
                i += 1;
                base[i - 1]
            } else {
                if i < base.len() && base[i].0 == delta[j].0 {
                    i += 1;
                }
                j += 1;
                delta[j - 1]
            };
            if v != -1 {
                merged.push((k, v));
                total += v;
            }
        }
        base = merged;
        println!("{} {total}", base.len());
    }
    for (k, v) in base {
        println!("{k} {v}");
    }
}
