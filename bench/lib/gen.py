# Inputs for bench/lib: deterministic (a fixed LCG), written once into the directory given.
#   python3 gen.py DIR   -> DIR/words.txt (wordfreq), DIR/rows.csv (lines), DIR/dna.fa (revcomp)
import os, sys
d = sys.argv[1]
os.makedirs(d, exist_ok=True)
seed = 42
def rnd():
    global seed
    seed = (seed * 6364136223846793005 + 1442695040888963407) & (2**64 - 1)
    return seed >> 33

# words.txt: about 60 MB of words from a 50,000-word vocabulary, Zipf-like (a word's index is a
# draw cubed), some capitalized, some with a comma, lines of 4 to 15 words
p = os.path.join(d, "words.txt")
if not os.path.exists(p):
    letters = "etaoinshrdlucmfwypvbgkjqxz"
    vocab = []
    for i in range(50000):
        n = 2 + rnd() % 9
        vocab.append("".join(letters[min(rnd() % 26, rnd() % 26)] for _ in range(n)))
    out = []
    size = 0
    while size < 60_000_000:
        k = 4 + rnd() % 12
        ws = []
        for _ in range(k):
            r = (rnd() % 1000000) / 1000000.0
            w = vocab[int(r * r * r * 49999)]
            if rnd() % 10 == 0: w = w.capitalize()
            if rnd() % 15 == 0: w += ","
            ws.append(w)
        line = " ".join(ws) + "\n"
        out.append(line); size += len(line)
    with open(p, "w") as f: f.write("".join(out))

# rows.csv: 2 million lines "id,name,city,amount,score"
p = os.path.join(d, "rows.csv")
if not os.path.exists(p):
    cities = ["Lisbon", "Osaka", "Lagos", "Lima", "Oslo", "Perth", "Quito", "Riga", "Sofia", "Tunis", "Hanoi", "Dakar"]
    out = ["id,name,city,amount,score\n"]
    for i in range(2_000_000):
        name = "user" + str(rnd() % 100000)
        city = cities[rnd() % len(cities)]
        amount = rnd() % 1000000 - 200000
        score = rnd() % 10000
        out.append(f"{i},{name},{city},{amount},{score // 100}.{score % 100:02d}\n")
    with open(p, "w") as f: f.write("".join(out))

# dna.fa: three sequences in FASTA form, 60 bases a line (the reverse-complement input)
p = os.path.join(d, "dna.fa")
if not os.path.exists(p):
    alu = ("GGCCGGGCGCGGTGGCTCACGCCTGTAATCCCAGCACTTTGGGAGGCCGAGGCGGGCGGATCACCTGAGGTCAGGAGTTCGAGACCAGCCTGGCCAACATGGTGAAACCCCGTCTCTACTAAAAATACAAAAATTAGCCGGGCGTGGTGGCGCGCGCCTGTAATCCCAGCTACTCGGGAGGCTGAGGCAGGAGAATCGCTTGAACCCGGGAGGCGGAGGTTGCAGTGAGCCGAGATCGCGCCACTGCACTCCAGCCTGGGCGACAGAGCGAGACTCCGTCTCAAAAA")
    lines = []
    def emit(name, seq):
        lines.append(">" + name + "\n")
        for i in range(0, len(seq), 60): lines.append(seq[i:i + 60] + "\n")
    emit("ONE Homo sapiens alu", (alu * (10_000_000 // len(alu) + 1))[:10_000_000])
    sym = "acgtACGTNnRYKMSWBDHV"
    emit("TWO IUB ambiguity codes", "".join(sym[rnd() % 20] for _ in range(5_000_000)))
    emit("THREE Homo sapiens frequency", "".join("acgt"[min(rnd() % 4, rnd() % 4)] for _ in range(10_000_000)))
    with open(p, "w") as f: f.write("".join(lines))
