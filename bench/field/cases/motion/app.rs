fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let (w, h) = (a[0] as usize, a[1] as usize);
    let mut bg = vec![0; w * h];
    for (t, frame) in a[2..].chunks_exact(w * h).enumerate() {
        let (mut lx, mut ly, mut rx, mut ry, mut count) = (w, h, -1i64, -1i64, 0);
        for y in 1..h - 1 {
            for x in 1..w - 1 {
                let k = y * w + x;
                let mut sum = 0;
                for p in [k - w, k, k + w] {
                    sum += frame[p - 1] + frame[p] + frame[p + 1];
                }
                let v = sum / 9;
                if t == 0 {
                    bg[k] = v;
                }
                if (bg[k] - v).abs() > 32 {
                    count += 1;
                    lx = lx.min(x);
                    ly = ly.min(y);
                    rx = rx.max(x as i64);
                    ry = ry.max(y as i64);
                }
                bg[k] = (7 * bg[k] + v) / 8;
            }
        }
        println!("{count} {lx} {ly} {rx} {ry}");
    }
}
