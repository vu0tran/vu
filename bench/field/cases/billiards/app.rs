fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let w = a[1];
    let stride = w / 32 + 3;
    let mut grid = vec![Vec::new(); (stride * stride) as usize];
    let mut balls: Vec<[i64; 4]> = a[2..]
        .chunks_exact(4)
        .map(|v| v.try_into().unwrap())
        .collect();
    let cell = |b: &[i64; 4]| (1 + b[1] / 32) * stride + 1 + b[0] / 32;
    let mut hits = 0;
    for _ in 0..a[0] {
        for g in &mut grid {
            g.clear();
        }
        for (i, b) in balls.iter_mut().enumerate() {
            for k in 0..2 {
                b[k] += b[k + 2];
                if b[k] < 8 || b[k] > w - 8 {
                    b[k + 2] *= -1;
                }
                b[k] = b[k].clamp(8, w - 8);
            }
            grid[cell(b) as usize].push(i);
        }
        for i in 0..balls.len() {
            let here = cell(&balls[i]);
            for row in -1..=1 {
                for col in -1..=1 {
                    for &j in &grid[(here + row * stride + col) as usize] {
                        if j <= i {
                            continue;
                        }
                        let dx = balls[i][0] - balls[j][0];
                        let dy = balls[i][1] - balls[j][1];
                        if dx.abs() >= 16 || dy.abs() >= 16 {
                            continue;
                        }
                        let (d, k) = if dx.abs() >= dy.abs() {
                            (dx, 2)
                        } else {
                            (dy, 3)
                        };
                        if d * (balls[i][k] - balls[j][k]) < 0 {
                            let v = balls[j][k];
                            balls[j][k] = balls[i][k];
                            balls[i][k] = v;
                            hits += 1;
                        }
                    }
                }
            }
        }
    }
    println!("{hits}");
    for [x, y, v, w] in balls {
        println!("{x} {y} {v} {w}");
    }
}
