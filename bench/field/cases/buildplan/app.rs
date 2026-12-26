fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let (n, m) = (a[0] as usize, a[1] as usize);
    let mut users = vec![Vec::new(); n];
    for e in a[2 + n..2 + n + 2 * m].chunks_exact(2) {
        users[e[0] as usize].push(e[1] as usize);
    }
    for &root in &a[2 + n + 2 * m..] {
        let root = root as usize;
        let mut finish = vec![0; n];
        finish[root] = a[2 + root];
        let (mut cpu, mut span, mut count) = (0, 0, 0);
        for i in root..n {
            let done = finish[i];
            if done == 0 {
                continue;
            }
            cpu += a[2 + i];
            count += 1;
            span = span.max(done);
            for &j in &users[i] {
                finish[j] = finish[j].max(done + a[2 + j]);
            }
        }
        println!("{count} {cpu} {span}");
    }
}
