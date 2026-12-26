// Joins orders to customers through a map and totals amounts per region.
use std::collections::HashMap;
fn rnd(s: &mut i64, n: i64) -> i64 {
    *s = (*s * 1103515245 + 12345) % 2147483648;
    (*s / 65536) % n
}

fn word(k: i64) -> String {
    const SYL: [&str; 8] = ["ka", "to", "mi", "ra", "ne", "su", "lo", "vi"];
    let mut w = String::new();
    let mut x = k;
    for _ in 0..3 {
        w.push_str(SYL[(x % 8) as usize]);
        x /= 8;
    }
    w
}

struct Cust {
    region: &'static str,
    tier: i64,
}

struct Order {
    cust: String,
    amount: i64,
}

fn main() {
    let mut seed = 11;
    let regions = ["north", "south", "east", "west", "central"];
    let mut custs: HashMap<String, Cust> = HashMap::new();
    for i in 0..20000 {
        let r = rnd(&mut seed, 5) as usize;
        custs.insert(format!("c{i}"), Cust { region: regions[r], tier: rnd(&mut seed, 3) });
    }
    let mut orders = Vec::new();
    for _ in 0..300000 {
        let cust = format!("c{}", rnd(&mut seed, 22000));
        orders.push(Order { cust, amount: 1 + rnd(&mut seed, 500) });
    }
    let mut totals: HashMap<String, i64> = HashMap::new();
    let mut missing = 0;
    for o in &orders {
        let Some(c) = custs.get(&o.cust) else {
            missing += 1;
            continue;
        };
        *totals.entry(format!("{}/{}", c.region, c.tier)).or_insert(0) += o.amount;
    }
    let mut keys: Vec<&String> = totals.keys().collect();
    keys.sort();
    for k in keys {
        println!("{} {}", k, totals[k]);
    }
    println!("missing {missing}");
}
