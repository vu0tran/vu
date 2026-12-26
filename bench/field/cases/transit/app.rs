fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let n = a[0] as usize;
    let end = 2 + a[1] as usize * 4;
    for q in a[end..].chunks_exact(3) {
        let (src, dst) = (q[0] as usize, q[1] as usize);
        let mut eta = vec![-1; n];
        let mut legs = vec![-1; n];
        eta[src] = q[2];
        legs[src] = 0;
        for row in a[2..end].chunks_exact(4) {
            if eta[dst] >= 0 && row[0] >= eta[dst] {
                break;
            }
            let (u, v) = (row[1] as usize, row[2] as usize);
            if eta[u] < 0 || eta[u] > row[0] {
                continue;
            }
            if eta[v] < 0 || row[3] < eta[v] || (row[3] == eta[v] && legs[u] + 1 < legs[v]) {
                eta[v] = row[3];
                legs[v] = legs[u] + 1;
            }
        }
        println!("{} {}", eta[dst], legs[dst]);
    }
}
