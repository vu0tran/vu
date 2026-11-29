// lines: read a CSV file from standard input a line at a time, split each line, parse its numbers,
// and total them by city (in first-seen order, as Vu's maps iterate).
use std::collections::HashMap;
use std::io::BufRead;

fn main() {
    let stdin = std::io::stdin();
    let mut header = true;
    let mut n = 0i64;
    let mut amount = 0i64;
    let mut score = 0.0f64;
    let mut by_city: HashMap<String, i64> = HashMap::new();
    let mut order: Vec<String> = Vec::new();
    let mut longest = String::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        if header {
            header = false;
            continue;
        }
        let f: Vec<&str> = line.split(',').collect();
        n += 1;
        let a: i64 = f[3].parse().unwrap_or(0);
        amount += a;
        score += f[4].parse::<f64>().unwrap_or(0.0);
        if let Some(v) = by_city.get_mut(f[2]) {
            *v += a;
        } else {
            by_city.insert(f[2].to_string(), a);
            order.push(f[2].to_string());
        }
        if f[1].len() > longest.len() {
            longest = f[1].to_string();
        }
    }
    println!("{} rows, amount {}, score {:.2}, longest name {}", n, amount, score, longest);
    for c in &order {
        println!("{} {}", c, by_city[c]);
    }
}
