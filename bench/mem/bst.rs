// Twin of bst.vu: unbalanced binary search tree with Option<Box<Node>>.
struct Node { key: i64, left: Option<Box<Node>>, right: Option<Box<Node>> }

fn insert(t: &mut Option<Box<Node>>, key: i64) {
    match t {
        Some(n) => {
            if key < n.key { insert(&mut n.left, key) } else if key > n.key { insert(&mut n.right, key) }
        }
        None => *t = Some(Box::new(Node { key, left: None, right: None })),
    }
}

fn has(t: &Option<Box<Node>>, key: i64) -> bool {
    match t {
        Some(n) => if key < n.key { has(&n.left, key) } else if key > n.key { has(&n.right, key) } else { true },
        None => false,
    }
}

fn depth(t: &Option<Box<Node>>) -> i64 {
    match t { Some(n) => 1 + depth(&n.left).max(depth(&n.right)), None => 0 }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(200000);
    let rounds: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(5);
    let mut total = 0i64;
    for r in 0..rounds {
        let mut root: Option<Box<Node>> = None;
        let mut x: i64 = 12345 + r;
        for _ in 0..n {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            insert(&mut root, (((x as u64) >> 33) as i64) % 1000000);
        }
        let mut hits = 0;
        for _ in 0..n {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            if has(&root, (((x as u64) >> 33) as i64) % 1000000) { hits += 1; }
        }
        total += hits + depth(&root);
    }
    println!("{}", total);
}
