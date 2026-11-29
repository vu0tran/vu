// k-nucleotide (the Benchmarks Game's, single-threaded): count every k-length piece of the third
// sequence of a FASTA file in a HashMap, for k = 1, 2, 3, 4, 6, 12 and 18.
use std::collections::HashMap;
use std::io::Write;

fn count(seq: &[u8], k: usize) -> HashMap<&[u8], i64> {
    let mut m: HashMap<&[u8], i64> = HashMap::new();
    for i in 0..seq.len() - k + 1 {
        *m.entry(&seq[i..i + k]).or_insert(0) += 1;
    }
    m
}

fn main() {
    let path = std::env::args().nth(1).unwrap_or("dna.fa".to_string());
    let text = std::fs::read(path).unwrap();
    let at = text.windows(6).position(|w| w == b">THREE").unwrap();
    let start = at + text[at..].iter().position(|&c| c == b'\n').unwrap() + 1;
    let mut seq: Vec<u8> = Vec::with_capacity(text.len() - start);
    for line in text[start..].split(|&c| c == b'\n') {
        seq.extend_from_slice(line);
    }
    seq.make_ascii_uppercase();
    let out = std::io::stdout();
    let mut out = std::io::BufWriter::new(out.lock());
    for k in 1..=2 {
        let m = count(&seq, k);
        let mut fs: Vec<(&[u8], i64)> = m.into_iter().collect();
        fs.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(b.0)));
        let total = (seq.len() - k + 1) as f64;
        for (key, n) in fs {
            writeln!(out, "{} {:.3}", std::str::from_utf8(key).unwrap(), 100.0 * n as f64 / total).unwrap();
        }
        writeln!(out).unwrap();
    }
    for s in ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"] {
        let m = count(&seq, s.len());
        writeln!(out, "{}\t{}", m.get(s.as_bytes()).copied().unwrap_or(0), s).unwrap();
    }
}
