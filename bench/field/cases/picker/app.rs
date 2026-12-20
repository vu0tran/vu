fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let w = a[0];
    let n = (w * a[1]) as usize;
    let mut pos = w as usize + 1;
    let mut queue = vec![];
    let mut dist = vec![0; n];
    let mut seen = vec![0; n];
    let (mut total, mut missed) = (0, 0);
    for rev in n + 2..a.len() {
        let goal = a[rev] as usize;
        seen[pos] = rev;
        dist[pos] = 0;
        queue.clear();
        queue.push(pos);
        let mut read = 0;
        while read < queue.len() && seen[goal] != rev {
            let k = queue[read];
            read += 1;
            for step in [-w, w, -1, 1] {
                let next = (k as i64 + step) as usize;
                if a[2 + next] != 0 || seen[next] == rev {
                    continue;
                }
                seen[next] = rev;
                dist[next] = dist[k] + 1;
                queue.push(next);
            }
        }
        if seen[goal] != rev {
            missed += 1;
        } else {
            total += dist[goal];
            pos = goal;
        }
    }
    println!("{total} {missed} {pos}");
}
