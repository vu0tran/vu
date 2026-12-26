fn main() {
    let path = std::env::args().nth(1).unwrap_or_else(|| "SPEC.md".into());
    let text = std::fs::read_to_string(path).unwrap();
    let (mut hits, mut length) = (0usize, 0usize);
    for line in text.split('\n') {
        let n = line.chars().count();
        if n > 100 && !line.contains("http") {
            hits += 1;
            length += n;
        }
    }
    println!("{hits} {length}");
}
