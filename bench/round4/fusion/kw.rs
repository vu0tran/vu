// Words checked against a keyword array.
fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).and_then(|s| s.parse().ok()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 5000000);
    let vocab = ["if", "x", "count", "else", "for", "total", "while", "i", "return", "name", "fn", "value", "let", "j", "var", "item"];
    let mut s: i64 = 12345;
    let words: Vec<String> = (0..n)
        .map(|_| {
            s = (s * 1103515245 + 12345) % 2147483648;
            vocab[((s >> 8) % vocab.len() as i64) as usize].to_string()
        })
        .collect();
    let mut hits = 0;
    let mut lens = 0;
    for w in &words {
        if let Some(k) = ["if", "else", "for", "while", "return", "fn", "let", "var", "match", "break"]
            .iter()
            .find(|&&k| w == k)
        {
            hits += 1;
            lens += k.len();
        }
    }
    println!("{} {}", hits, lens);
}
