// Twin of llist.vu: singly linked lists with Option<Box<Cell>>.
struct Cell { v: i64, next: Option<Box<Cell>> }

fn sum(l: &Option<Box<Cell>>) -> i64 { match l { Some(c) => c.v + sum(&c.next), None => 0 } }

fn reverse(l: Option<Box<Cell>>) -> Option<Box<Cell>> {
    let mut cur = l;
    let mut out = None;
    while let Some(mut c) = cur {
        cur = c.next.take();
        c.next = out;
        out = Some(c);
    }
    out
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let k: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(4000);
    let len: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(1000);
    let mut total = 0i64;
    for i in 0..k {
        let mut l: Option<Box<Cell>> = None;
        for j in 0..len { l = Some(Box::new(Cell { v: (i * j) % 1000, next: l })); }
        let r = reverse(l);
        total += sum(&r);
    }
    println!("{}", total);
}
