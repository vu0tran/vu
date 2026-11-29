// bench/mbt.rs with the thread count from OMP_NUM_THREADS and MD5 written out (no crates).
use std::thread;

fn inside(cr: f64, ci: f64) -> bool {
    let (mut zr, mut zi, mut tr, mut ti) = (0.0f64, 0.0f64, 0.0f64, 0.0f64);
    for _ in 0..10 {
        for _ in 0..5 {
            zi = (zr + zr) * zi + ci;
            zr = tr - ti + cr;
            tr = zr * zr;
            ti = zi * zi;
        }
        if tr + ti > 4.0 {
            return false;
        }
    }
    true
}

fn main() {
    let n: usize = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(200);
    let size = (n + 7) / 8 * 8;
    let row = size / 8;
    let inv = 2.0 / size as f64;
    println!("P4\n{} {}", size, size);
    let mut px = vec![0u8; size * row];
    let threads: usize = std::env::var("OMP_NUM_THREADS").ok().and_then(|s| s.parse().ok()).unwrap_or(1);
    // Interleave rows across threads so each gets a similar share of the expensive ones.
    let mut work: Vec<Vec<(usize, &mut [u8])>> = (0..threads).map(|_| Vec::new()).collect();
    for (y, r) in px.chunks_mut(row).enumerate() {
        work[y % threads].push((y, r));
    }
    thread::scope(|s| {
        for rows in work {
            s.spawn(move || {
                for (y, r) in rows {
                    let ci = y as f64 * inv - 1.0;
                    for x in 0..row {
                        let mut byte = 0u8;
                        for bit in 0..8 {
                            if inside((x * 8 + bit) as f64 * inv - 1.5, ci) {
                                byte |= 0x80 >> bit;
                            }
                        }
                        r[x] = byte;
                    }
                }
            });
        }
    });
    println!("{}", md5_hex(&px));
}

fn md5_hex(data: &[u8]) -> String {
    let s: [u32; 64] = [7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
        4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21];
    let k: Vec<u32> = (0..64).map(|i| ((i as f64 + 1.0).sin().abs() * 4294967296.0) as u32).collect();
    let mut msg = data.to_vec();
    let bits = (data.len() as u64).wrapping_mul(8);
    msg.push(0x80);
    while msg.len() % 64 != 56 { msg.push(0); }
    msg.extend_from_slice(&bits.to_le_bytes());
    let (mut a0, mut b0, mut c0, mut d0) = (0x67452301u32, 0xefcdab89u32, 0x98badcfeu32, 0x10325476u32);
    for chunk in msg.chunks(64) {
        let m: Vec<u32> = (0..16).map(|w| u32::from_le_bytes([chunk[w * 4], chunk[w * 4 + 1], chunk[w * 4 + 2], chunk[w * 4 + 3]])).collect();
        let (mut a, mut b, mut c, mut d) = (a0, b0, c0, d0);
        for i in 0..64 {
            let (f, g) = if i < 16 { ((b & c) | (!b & d), i) } else if i < 32 { ((d & b) | (!d & c), (5 * i + 1) % 16) }
                else if i < 48 { (b ^ c ^ d, (3 * i + 5) % 16) } else { (c ^ (b | !d), (7 * i) % 16) };
            let f2 = f.wrapping_add(a).wrapping_add(k[i]).wrapping_add(m[g]);
            a = d; d = c; c = b;
            b = b.wrapping_add(f2.rotate_left(s[i]));
        }
        a0 = a0.wrapping_add(a); b0 = b0.wrapping_add(b); c0 = c0.wrapping_add(c); d0 = d0.wrapping_add(d);
    }
    let mut out = String::new();
    for v in [a0, b0, c0, d0] { for byte in v.to_le_bytes() { out += &format!("{:02x}", byte); } }
    out
}
