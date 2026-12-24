fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let (n, b) = (a[0] as usize, a[1] as usize);
    let start = 2 + 3 * (n - b);
    let mut cells = vec![0i64; n];
    let mut dirty = vec![0; n];
    let mut total = 0;
    for (i, edit) in a[start..].chunks_exact(2).enumerate() {
        let k = edit[0] as usize;
        total += edit[1] - cells[k];
        cells[k] = edit[1];
        dirty[k] = i + 1;
        for (off, row) in a[2..start].chunks_exact(3).enumerate() {
            let j = b + off;
            let (l, h, w) = (row[0] as usize, row[1] as usize, row[2]);
            if dirty[l] != i + 1 && dirty[h] != i + 1 {
                continue;
            }
            let v = (cells[l] * w + cells[h] * (100 - w)) / 100;
            if v != cells[j] {
                dirty[j] = i + 1;
                total += v - cells[j];
                cells[j] = v;
            }
        }
        println!("{} {}", cells[n - 1], total);
    }
}
