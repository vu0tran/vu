// Membership in a literal array of consts.
const N_IF: i64 = 3;
const N_FOR: i64 = 7;
const N_WHILE: i64 = 11;
const N_DO: i64 = 19;
const N_SWITCH: i64 = 23;

fn arg(i: usize, d: i64) -> i64 {
    std::env::args().nth(i).and_then(|s| s.parse().ok()).unwrap_or(d)
}

fn main() {
    let n = arg(1, 5000000);
    let vocab = ["if", "x", "count", "else", "for", "total", "while", "i", "return", "name", "fn", "value", "let", "j", "var", "item"];
    let mut kinds: Vec<i64> = Vec::new();
    let mut words: Vec<String> = Vec::new();
    let mut s: i64 = 12345;
    for _ in 0..n {
        s = (s * 1103515245 + 12345) % 2147483648;
        kinds.push((s >> 8) % 32);
        words.push(vocab[((s >> 13) % vocab.len() as i64) as usize].to_string());
    }
    let loops = kinds.iter().filter(|k| [N_IF, N_FOR, N_WHILE, N_DO, N_SWITCH].contains(k)).count();
    let kw = words
        .iter()
        .filter(|w| ["if", "else", "for", "while", "return", "fn", "let", "var"].contains(&w.as_str()))
        .count();
    println!("{} {}", loops, kw);
}
