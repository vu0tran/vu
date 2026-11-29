// reverse-complement (the Benchmarks Game's): each sequence of a FASTA file reversed and
// complemented, 60 bases a line.
use std::io::Write;

fn flush_seq(seq: &[u8], comp: &[u8; 256], out: &mut Vec<u8>) {
    let mut col = 0;
    for &c in seq.iter().rev() {
        out.push(comp[c as usize]);
        col += 1;
        if col == 60 {
            out.push(b'\n');
            col = 0;
        }
    }
    if col > 0 {
        out.push(b'\n');
    }
}

fn main() {
    let path = std::env::args().nth(1).unwrap_or("dna.fa".to_string());
    let text = std::fs::read(path).unwrap();
    let mut comp = [0u8; 256];
    for i in 0..256 {
        comp[i] = i as u8;
    }
    let from = b"ACGTUMRWSYKVHDBNacgtumrwsykvhdbn";
    let to = b"TGCAAKYWSRMBDHVNTGCAAKYWSRMBDHVN";
    for i in 0..from.len() {
        comp[from[i] as usize] = to[i];
    }
    let mut out: Vec<u8> = Vec::with_capacity(text.len());
    let mut seq: Vec<u8> = Vec::new();
    for line in text.split(|&c| c == b'\n') {
        if line.is_empty() {
            continue;
        }
        if line[0] == b'>' {
            flush_seq(&seq, &comp, &mut out);
            seq.clear();
            out.extend_from_slice(line);
            out.push(b'\n');
        } else {
            seq.extend_from_slice(line);
        }
    }
    flush_seq(&seq, &comp, &mut out);
    std::io::stdout().lock().write_all(&out).unwrap();
}
