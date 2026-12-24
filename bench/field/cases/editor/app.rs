fn shift(src: &mut Vec<u8>, dst: &mut Vec<u8>, n: usize) {
    for _ in 0..n.min(src.len()) {
        dst.push(src.pop().unwrap());
    }
}
fn main() {
    let text = std::io::read_to_string(std::io::stdin()).unwrap();
    let mut lines = text.lines();
    let mut left = lines.next().unwrap().as_bytes().to_vec();
    let mut right = Vec::new();
    for s in lines {
        match s.as_bytes()[0] {
            b'Q' => println!("{} {}", left.len(), left.len() + right.len()),
            b'I' => left.extend_from_slice(&s.as_bytes()[2..]),
            cmd => {
                let n = s[2..].parse().unwrap();
                match cmd {
                    b'B' => left.truncate(left.len().saturating_sub(n)),
                    b'L' => shift(&mut left, &mut right, n),
                    _ => shift(&mut right, &mut left, n),
                }
            }
        }
    }
    let n = right.len();
    shift(&mut right, &mut left, n);
    println!("{}", String::from_utf8(left).unwrap());
}
