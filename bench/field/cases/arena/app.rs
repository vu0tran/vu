fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let n = a[0] as usize;
    let mut xs: Vec<_> = (0..a[0]).map(|i| i * 173 % 1024).collect();
    let mut ys: Vec<_> = (0..a[0]).map(|i| i * 317 % 1024).collect();
    let mut hp = vec![100; n];
    let mut hits = vec![0; n];
    let mut ready = vec![0; n];
    for (t, row) in a[1..].chunks_exact(n * 3).enumerate() {
        for i in 0..n {
            if hp[i] > 0 {
                xs[i] = (xs[i] + row[i * 3]).clamp(0, 1023);
                ys[i] = (ys[i] + row[i * 3 + 1]).clamp(0, 1023);
            }
        }
        let mut damage = vec![0; n];
        for i in 0..n {
            if hp[i] == 0 || ready[i] > t || row[3 * i + 2] == 0 {
                continue;
            }
            let mut target = None;
            let mut best = 40001;
            for j in 0..n {
                if i == j || hp[j] == 0 {
                    continue;
                }
                let dx = xs[i] - xs[j];
                let dy = ys[i] - ys[j];
                let d = dx * dx + dy * dy;
                if d < best {
                    best = d;
                    target = Some(j);
                }
            }
            if let Some(j) = target {
                damage[j] += 2;
                hits[i] += 1;
                ready[i] = t + 4;
            }
        }
        for i in 0..n {
            hp[i] = (hp[i] - damage[i]).max(0);
        }
    }
    for i in 0..n {
        println!("{i} {} {} {} {}", xs[i], ys[i], hp[i], hits[i]);
    }
}
