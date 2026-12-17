// Rust comparison for rows.vu, including input construction and all passes.
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

fn group(n: usize, passes: usize) -> i64 {
    let labels: Vec<_> = (0..n).map(|i| format!("store-{}", i % 701)).collect();
    let mut weights: Vec<_> = (0..n).map(|i| (i % 101) as i64).collect();
    let mut answer = 0;
    for k in 0..passes {
        weights[k % n] += 1;
        let mut sums: HashMap<&str, i64> = HashMap::new();
        for (label, weight) in labels.iter().zip(&weights) {
            *sums.entry(label).or_default() += weight;
        }
        answer += sums.values().map(|s| s * s).sum::<i64>();
    }
    answer
}

#[derive(Serialize, Deserialize)]
struct Row {
    amount: i64,
}

fn parse(n: usize, passes: usize) -> i64 {
    let rows: Vec<_> = (0..n)
        .map(|i| Row {
            amount: (i % 127) as i64,
        })
        .collect();
    let text = serde_json::to_string(&rows).unwrap();
    let mut total = 0;
    for _ in 0..passes {
        let decoded: Vec<Row> = serde_json::from_str(&text).unwrap();
        total += decoded.iter().map(|r| r.amount).sum::<i64>();
    }
    total
}

fn products(n: usize, passes: usize) -> u64 {
    let mut x = vec![1.0; n];
    let rows: Vec<Vec<_>> = (0..n)
        .map(|i| (0..n).map(|j| ((i + j) % 127) as f64 / 7.0).collect())
        .collect();
    let mut total = 0.0f64;
    for k in 0..passes {
        x[k % n] += 1.0;
        for row in &rows {
            total += row.iter().zip(&x).map(|(a, b)| a * b).sum::<f64>();
        }
    }
    total.to_bits()
}

fn build(n: usize) -> usize {
    let src: Vec<_> = (0..4 * n).map(|i| i % n).collect();
    let dst: Vec<_> = (0..4 * n).map(|i| (i * 31 + i / n) % n).collect();
    let mut adj = vec![Vec::new(); n];
    for (u, v) in src.iter().zip(&dst) {
        adj[*u].push(*v);
    }
    adj.iter()
        .map(|row| row.iter().enumerate().map(|(i, v)| i * v).sum::<usize>())
        .sum()
}

fn translate(n: usize, passes: usize) -> usize {
    let digits: Vec<u8> = (0..16).rev().collect();
    let mut data: Vec<_> = (0..n).map(|i| (i % 16) as u8).collect();
    for _ in 0..passes {
        for b in &mut data {
            *b = digits[*b as usize];
        }
    }
    data.iter().map(|b| *b as usize).sum()
}

#[derive(Serialize, Deserialize)]
struct Order {
    account: usize,
    description: String,
    amount: i64,
}

fn orders(n: usize, passes: usize) -> i64 {
    let rows: Vec<_> = (0..n)
        .map(|i| Order {
            account: i % 17,
            description: format!("payment {i}"),
            amount: (i % 127) as i64,
        })
        .collect();
    let text = serde_json::to_string(&rows).unwrap();
    let mut total = 0;
    for _ in 0..passes {
        let decoded: Vec<Order> = serde_json::from_str(&text).unwrap();
        total += decoded.iter().map(|r| r.amount).sum::<i64>();
    }
    total
}

fn main() {
    let mut args = std::env::args()
        .skip(1)
        .map(|s| s.parse::<usize>().unwrap());
    let test = args.next().unwrap();
    let n = args.next().unwrap();
    let passes = args.next().unwrap();
    match test {
        1 => println!("{}", group(n, passes)),
        2 => println!("{}", parse(n, passes)),
        3 => println!("{}", products(n, passes)),
        4 => println!("{}", build(n)),
        5 => println!("{}", translate(n, passes)),
        6 => println!("{}", orders(n, passes)),
        _ => panic!("expected case 1 through 6"),
    }
}
