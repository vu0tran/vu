// Eight-track offline bounce, with no dependencies outside std.
use std::io::{self, Write};

const STEP: usize = 6000;
const CHORDS: [[f64; 3]; 4] = [
    [220.0, 261.63, 329.63],
    [174.61, 220.0, 261.63],
    [130.81, 164.81, 196.0],
    [196.0, 246.94, 293.66],
];
const ARP: [usize; 8] = [0, 1, 2, 1, 0, 2, 1, 2];
const PLUCK: [usize; 4] = [2, 1, 0, 1];

// Gain, right pan, filter, attack, release, delay send.
struct Track(f64, f64, f64, f64, f64, f64);
const TRACKS: [Track; 8] = [
    Track(0.68, 0.50, 0.045, 0.008, 0.001, 0.02),
    Track(0.30, 0.20, 0.09, 0.0005, 0.0006, 0.25),
    Track(0.28, 0.80, 0.08, 0.0005, 0.0006, 0.25),
    Track(0.25, 0.42, 0.10, 0.0005, 0.0006, 0.25),
    Track(0.23, 0.27, 0.19, 0.01, 0.0012, 0.50),
    Track(0.24, 0.78, 0.23, 0.02, 0.001, 0.55),
    Track(0.95, 0.50, 0.14, 0.04, 0.001, 0.0),
    Track(0.31, 0.62, 0.86, 0.08, 0.004, 0.10),
];

fn note(id: usize, t: usize) -> (f64, usize) {
    let chord = CHORDS[t / 16 % 4];
    let s = t % 16;
    match id {
        0 => (chord[0] / 2.0, if s % 2 == 0 { 5200 } else { 0 }),
        1..=3 => (chord[id - 1], if s == 15 { 0 } else { 6000 }),
        4 => (2.0 * chord[ARP[s % 8]], 3000),
        5 => (4.0 * chord[PLUCK[s / 4]], if s % 4 == 2 { 1500 } else { 0 }),
        6 => (0.0, if s % 4 == 0 { 950 } else { 0 }),
        _ => (0.0, if s % 4 == 2 { 800 } else { 160 }),
    }
}

#[derive(Default, Clone, Copy)]
struct Voice {
    phase: f64,
    env: f64,
    p: f64,
    q: f64,
    prev: f64,
    seed: u32,
}

#[derive(Default, Clone, Copy)]
struct Frame {
    left: f64,
    right: f64,
    send_l: f64,
    send_r: f64,
}

impl Voice {
    fn mix(&mut self, id: usize, bus: &mut [Frame], start: usize) {
        let Track(gain, pan, pole, attack, release, send) = TRACKS[id];
        let mut i = 0;
        while i < bus.len() {
            let offset = (start + i) % STEP;
            let (hz, gate) = note(id, (start + i) / STEP);
            let end = bus.len().min(i + STEP - offset);
            if id == 6 && offset == 0 && gate > 0 {
                self.phase = 0.0;
            }
            for (k, frame) in bus[i..end].iter_mut().enumerate() {
                if offset + k < gate {
                    self.env += (1.0 - self.env) * attack;
                } else {
                    self.env += (0.0 - self.env) * release;
                }
                let raw = if id == 7 {
                    self.seed = self.seed.wrapping_mul(1664525).wrapping_add(1013904223);
                    let noise = (self.seed >> 16) as f64 / 32768.0 - 1.0;
                    let sample = noise - self.prev;
                    self.prev = noise;
                    sample
                } else {
                    let freq = if id == 6 {
                        46.0 + 110.0 * self.env * self.env
                    } else {
                        hz
                    };
                    self.phase += freq / 48000.0;
                    if self.phase >= 1.0 {
                        self.phase -= 1.0;
                    }
                    let tri = 1.0 - 4.0 * (self.phase - 0.5).abs();
                    if (1..=3).contains(&id) {
                        0.6 * tri + 0.4 * (2.0 * self.phase - 1.0)
                    } else {
                        tri
                    }
                };

                self.p += (raw * self.env - self.p) * pole;
                self.q += (self.p - self.q) * pole;
                let level = self.q * gain;
                let l = level * (1.0 - pan);
                let r = level * pan;
                frame.left += l;
                frame.right += r;
                frame.send_l += l * send;
                frame.send_r += r * send;
            }
            i = end;
        }
    }
}

struct Master {
    left: Vec<f64>,
    right: Vec<f64>,
    a: usize,
    b: usize,
    detector: f64,
}

impl Master {
    fn new() -> Self {
        Self {
            left: vec![0.0; 18000],
            right: vec![0.0; 12000],
            a: 0,
            b: 0,
            detector: 0.0,
        }
    }

    fn finish(&mut self, bus: &[Frame], pcm: &mut Vec<u8>) {
        for frame in bus {
            let l = self.left[self.a];
            let r = self.right[self.b];
            self.left[self.a] = frame.send_l + 0.38 * r;
            self.right[self.b] = frame.send_r + 0.38 * l;
            self.a += 1;
            self.b += 1;
            if self.a == self.left.len() {
                self.a = 0;
            }
            if self.b == self.right.len() {
                self.b = 0;
            }
            let left = frame.left + 0.65 * l;
            let right = frame.right + 0.65 * r;
            let peak = left.abs().max(right.abs());
            let rate = if peak > self.detector { 0.012 } else { 0.0004 };
            self.detector += (peak - self.detector) * rate;
            let gain = if self.detector > 0.28 {
                (0.28 + (self.detector - 0.28) * 0.25) / self.detector
            } else {
                1.0
            };
            for sample in [left, right] {
                let x = (sample * gain * 1.7).clamp(-1.0, 1.0);
                pcm.extend_from_slice(&((x * 32767.0) as i16).to_le_bytes());
            }
        }
    }
}

fn header(out: &mut impl Write, frames: usize) -> io::Result<()> {
    let bytes = frames as u32 * 4;
    out.write_all(b"RIFF")?;
    out.write_all(&(36 + bytes).to_le_bytes())?;
    out.write_all(b"WAVEfmt ")?;
    out.write_all(&16u32.to_le_bytes())?;
    out.write_all(&1u16.to_le_bytes())?;
    out.write_all(&2u16.to_le_bytes())?;
    out.write_all(&48000u32.to_le_bytes())?;
    out.write_all(&192000u32.to_le_bytes())?;
    out.write_all(&4u16.to_le_bytes())?;
    out.write_all(&16u16.to_le_bytes())?;
    out.write_all(b"data")?;
    out.write_all(&bytes.to_le_bytes())
}

fn render(frames: usize, block_size: usize, wav: bool) -> io::Result<i64> {
    let mut voices = [Voice::default(); 8];
    voices[7].seed = 7;
    let mut master = Master::new();
    let mut bus = vec![Frame::default(); block_size];
    let mut pcm = Vec::with_capacity(block_size * 4);
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut h = 0i64;
    if wav {
        header(&mut out, frames)?;
    }
    for start in (0..frames).step_by(block_size) {
        let count = block_size.min(frames - start);
        let block = &mut bus[..count];
        block.fill(Frame::default());
        for (id, voice) in voices.iter_mut().enumerate() {
            voice.mix(id, block, start);
        }
        pcm.clear();
        master.finish(block, &mut pcm);
        for frame in pcm.chunks_exact(4) {
            let word = u32::from_le_bytes(frame.try_into().unwrap());
            h = h.wrapping_mul(1000003).wrapping_add(word as i64);
        }
        if wav {
            out.write_all(&pcm)?;
        }
    }
    out.flush()?;
    Ok(h)
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let n = args.get(1).map_or(8640000, |x| x.parse().unwrap_or(0));
    let size = args.get(2).map_or(511, |x| x.parse().unwrap_or(0));
    let wav = args.len() == 4 && args[3] == "--wav";
    if !(1..=28800000).contains(&n) || !(1..=65536).contains(&size) || (args.len() > 3 && !wav) {
        eprintln!("usage: audio [frames [block_size [--wav]]]");
        std::process::exit(2);
    }
    let digest = render(n, size, wav)?;
    let result = format!("audio frames={n} checksum={digest}");
    if wav {
        eprintln!("{result}");
    } else {
        println!("{result}");
    }
    Ok(())
}
