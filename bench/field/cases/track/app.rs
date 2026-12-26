fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let n = a[0] as usize;
    let stride = 1 + 3 * n;
    let count = (a.len() - 1) / stride;
    let mut prev = vec![0; n];
    let mut next = vec![0; n];
    let mut parent = vec![0; n * count];
    for t in 0..count {
        let row = 1 + t * stride;
        for j in 0..n {
            let p = row + 1 + j * 3;
            let (mut best, mut src) = (0, 0);
            if t > 0 {
                for i in 0..n {
                    let q = row - stride + 1 + i * 3;
                    let step = (a[p] - a[q]).abs() + (a[p + 1] - a[q + 1]).abs();
                    let score = prev[i] + 3 * (step - a[row]).abs();
                    if i == 0 || score < best {
                        best = score;
                        src = i;
                    }
                }
            }
            next[j] = best + a[p + 2];
            parent[t * n + j] = src;
        }
        std::mem::swap(&mut prev, &mut next);
    }
    let mut id = (0..n).min_by_key(|&i| prev[i]).unwrap();
    println!("{}", prev[id]);
    let mut path = vec![0; count];
    for t in (0..count).rev() {
        path[t] = id;
        id = parent[t * n + id];
    }
    for (t, j) in path.into_iter().enumerate() {
        let p = 2 + t * stride + j * 3;
        println!("{} {}", a[p], a[p + 1]);
    }
}
