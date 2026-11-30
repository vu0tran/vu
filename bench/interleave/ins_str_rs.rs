// Twin of ins_str.vu: counting 4M Str keys (half distinct) in a std HashMap<String, i64> with FxHash
// (rustc's own hasher: a multiply and rotate per 8 bytes), the counting loop timed alone.
use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};
use std::time::Instant;
#[derive(Default)]
struct Fx(u64);
impl Hasher for Fx {
    fn finish(&self) -> u64 { self.0 }
    fn write(&mut self, b: &[u8]) {
        let mut h = self.0;
        let mut c = b.chunks_exact(8);
        for w in &mut c { h = (h.rotate_left(5) ^ u64::from_le_bytes(w.try_into().unwrap())).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95); }
        for &x in c.remainder() { h = (h.rotate_left(5) ^ x as u64).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95); }
        self.0 = h;
    }
}
fn main() {
    let n: i64 = std::env::var("N").ok().and_then(|s| s.parse().ok()).unwrap_or(4000000);
    let mut x = 12345i64;
    let mut words: Vec<String> = Vec::new();
    for _ in 0..n / 2 {
        x = (x as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407) as i64;
        words.push(format!("w{}", (x as u64) >> 24));
    }
    let mut order: Vec<String> = Vec::new();
    for i in 0..n { order.push(words[((i / 2 + (i % 2) * 500000) % (n / 2)) as usize].clone()); }
    let t0 = Instant::now();
    let mut m: HashMap<String, i64, BuildHasherDefault<Fx>> = HashMap::default();
    for w in &order { if let Some(v) = m.get_mut(w.as_str()) { *v += 1 } else { m.insert(w.clone(), 1); } }
    let t1 = Instant::now();
    eprintln!("lookup loop {:.3} s (counts)", (t1 - t0).as_secs_f64());
    let mut s = 0i64;
    for w in &words { s += m[w]; }
    println!("{} {}", m.len(), s);
}
