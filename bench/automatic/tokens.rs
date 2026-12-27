fn in_name(c: u8) -> bool { c.is_ascii_alphanumeric() || c == b'_' }
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let text = std::fs::read(&a[1]).unwrap();
    let passes: usize = a[2].parse().unwrap();
    let (mut names, mut numbers, mut other, mut sum) = (0i64, 0i64, 0i64, 0i64);
    for _ in 0..passes {
        let mut i = 0;
        while i < text.len() {
            let c = text[i];
            if c.is_ascii_digit() {
                let mut j = i;
                while j < text.len() && text[j].is_ascii_digit() { j += 1; }
                numbers += 1; sum += (j - i) as i64; i = j;
            } else if in_name(c) {
                let mut j = i;
                while j < text.len() && in_name(text[j]) { j += 1; }
                names += 1; sum += (j - i) as i64 * 3; i = j;
            } else { other += 1; i += 1; }
        }
    }
    println!("{} {} {} {}", names, numbers, other, sum);
}
