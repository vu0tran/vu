use std::io::Write;
fn main() {
    let text = std::io::read_to_string(std::io::stdin()).unwrap();
    let mut it = text.bytes();
    let Some(first) = it.next() else {
        return;
    };
    let mut dict = std::collections::HashMap::<u32, u16>::new();
    let mut out = Vec::new();
    let mut code = first as u16;
    for b in it {
        let k = code as u32 * 256 + b as u32;
        if let Some(&v) = dict.get(&k) {
            code = v;
        } else {
            out.extend_from_slice(&code.to_le_bytes());
            if dict.len() < 3840 {
                dict.insert(k, dict.len() as u16 + 256);
            } else {
                dict = std::collections::HashMap::new();
            }
            code = b as u16;
        }
    }
    out.extend_from_slice(&code.to_le_bytes());
    std::io::stdout().write_all(&out).unwrap();
}
