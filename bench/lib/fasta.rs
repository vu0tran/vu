// fasta (the Benchmarks Game's, single-threaded): three DNA sequences, one repeated and two drawn
// from a linear congruential generator by cumulative probabilities, written 60 bases a line.
use std::io::Write;

struct Rng {
    seed: i64,
}

impl Rng {
    fn rand(&mut self) -> f64 {
        self.seed = (self.seed * 3877 + 29573) % 139968;
        self.seed as f64 / 139968.0
    }
}

fn repeat(title: &str, alu: &[u8], n: usize, out: &mut Vec<u8>) {
    out.extend_from_slice(title.as_bytes());
    let mut k = 0;
    let mut left = n;
    while left > 0 {
        let m = left.min(60);
        for _ in 0..m {
            out.push(alu[k]);
            k += 1;
            if k == alu.len() {
                k = 0;
            }
        }
        out.push(b'\n');
        left -= m;
    }
}

fn random(title: &str, syms: &[u8], probs: &[f64], n: usize, r: &mut Rng, out: &mut Vec<u8>, w: &mut impl Write) {
    out.extend_from_slice(title.as_bytes());
    let mut cum = Vec::new();
    let mut acc = 0.0;
    for p in probs {
        acc += p;
        cum.push(acc);
    }
    let mut left = n;
    while left > 0 {
        let m = left.min(60);
        for _ in 0..m {
            let x = r.rand();
            let mut i = 0;
            while i < cum.len() - 1 && x >= cum[i] {
                i += 1;
            }
            out.push(syms[i]);
        }
        out.push(b'\n');
        left -= m;
        if out.len() > 1000000 {
            w.write_all(out).unwrap();
            out.clear();
        }
    }
}

fn main() {
    let n: usize = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(1000);
    let alu = b"GGCCGGGCGCGGTGGCTCACGCCTGTAATCCCAGCACTTTGGGAGGCCGAGGCGGGCGGATCACCTGAGGTCAGGAGTTCGAGACCAGCCTGGCCAACATGGTGAAACCCCGTCTCTACTAAAAATACAAAAATTAGCCGGGCGTGGTGGCGCGCGCCTGTAATCCCAGCTACTCGGGAGGCTGAGGCAGGAGAATCGCTTGAACCCGGGAGGCGGAGGTTGCAGTGAGCCGAGATCGCGCCACTGCACTCCAGCCTGGGCGACAGAGCGAGACTCCGTCTCAAAAA";
    let stdout = std::io::stdout();
    let mut w = stdout.lock();
    let mut out: Vec<u8> = Vec::new();
    let mut r = Rng { seed: 42 };
    repeat(">ONE Homo sapiens alu\n", alu, 2 * n, &mut out);
    random(">TWO IUB ambiguity codes\n", b"acgtBDHKMNRSVWY", &[0.27, 0.12, 0.12, 0.27, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02], 3 * n, &mut r, &mut out, &mut w);
    random(">THREE Homo sapiens frequency\n", b"acgt", &[0.3029549426680, 0.1979883004921, 0.1975473066391, 0.3015094502008], 5 * n, &mut r, &mut out, &mut w);
    w.write_all(&out).unwrap();
}
