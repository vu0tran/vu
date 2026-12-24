struct Queue {
    prev: Vec<usize>,
    next: Vec<usize>,
    head: usize,
    tail: usize,
    size: usize,
}
const EMPTY: usize = usize::MAX;
impl Queue {
    fn unlink(&mut self, k: usize) {
        let (l, h) = (self.prev[k], self.next[k]);
        if l == EMPTY {
            self.head = h
        } else {
            self.next[l] = h
        }
        if h == EMPTY {
            self.tail = l
        } else {
            self.prev[h] = l
        }
        self.size -= 1;
    }
}
fn main() {
    let input = std::io::read_to_string(std::io::stdin()).unwrap();
    let a: Vec<i64> = input
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let n = a[1] as usize;
    let mut q = Queue {
        prev: vec![EMPTY; n],
        next: vec![EMPTY; n],
        head: EMPTY,
        tail: EMPTY,
        size: 0,
    };
    let mut sizes = vec![0; n];
    let mut expires = vec![0; n];
    let (mut hits, mut misses, mut evicted, mut sent) = (0, 0, 0, 0);
    for (t, row) in a[2..].chunks_exact(3).enumerate() {
        let k = row[0] as usize;
        if sizes[k] != 0 {
            q.unlink(k);
            if expires[k] <= t as i64 {
                sizes[k] = 0;
            }
        }
        if row[1] == 0 {
            if sizes[k] == 0 {
                misses += 1;
                continue;
            }
            hits += 1;
            sent += sizes[k];
        } else {
            sizes[k] = row[1];
            expires[k] = t as i64 + row[2];
        }
        if q.size == a[0] as usize {
            let old = q.tail;
            q.unlink(old);
            sizes[old] = 0;
            evicted += 1;
        }
        q.prev[k] = EMPTY;
        q.next[k] = q.head;
        if q.head != EMPTY {
            q.prev[q.head] = k;
        } else {
            q.tail = k;
        }
        q.head = k;
        q.size += 1;
    }
    println!("{hits} {misses} {evicted} {sent}");
}
