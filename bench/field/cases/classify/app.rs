fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let (d, h, c) = (a[0] as usize, a[1] as usize, a[2] as usize);
    let layer = 3 + d * h;
    let start = layer + h * c;
    let mut hidden = vec![0; h];
    for row in a[start..].chunks_exact(d) {
        for (v, weights) in hidden.iter_mut().zip(a[3..layer].chunks_exact(d)) {
            let sum: i64 = row.iter().zip(weights).map(|(x, w)| x * w).sum();
            *v = (sum / 32).clamp(0, 127);
        }
        let (mut best, mut second, mut label) = (i64::MIN, i64::MIN, 0);
        for (j, ws) in a[layer..start].chunks_exact(h).enumerate() {
            let sum: i64 = hidden.iter().zip(ws).map(|(x, w)| x * w).sum();
            if sum > best {
                second = best;
                best = sum;
                label = j;
            } else if sum > second {
                second = sum;
            }
        }
        println!("{label} {best} {}", best - second);
    }
}
