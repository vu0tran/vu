// textops: everyday text work on a CSV file: lines split, fields trimmed, searched (find,
// contains, starts_with, matches), replaced, upper-cased, parsed as numbers, grouped into a
// HashMap<String, Vec<i64>> (reported in first-seen order, as Vu's maps iterate), and a report
// built with push_str and join.
use std::collections::HashMap;

fn main() {
    let path = std::env::args().nth(1).unwrap_or("rows.csv".to_string());
    let text = std::fs::read_to_string(path).unwrap();
    let mut groups: HashMap<String, Vec<i64>> = HashMap::new();
    let mut order: Vec<String> = Vec::new();
    let (mut found, mut digits, mut long_names) = (0, 0, 0);
    let mut report = String::new();
    let mut n = 0;
    for line in text.split('\n') {
        if line.is_empty() || line.starts_with("id,") {
            continue;
        }
        let f: Vec<&str> = line.split(',').collect();
        let city = f[2].trim();
        let name = f[1].replace("user", "u-");
        if name.contains("77") {
            found += 1;
        }
        digits += name.matches('1').count();
        if name.find("-9").is_some() {
            long_names += 1;
        }
        let amount: i64 = f[3].parse().unwrap_or(0);
        let key = city.to_uppercase();
        if let Some(xs) = groups.get_mut(&key) {
            xs.push(amount);
        } else {
            order.push(key.clone());
            groups.insert(key, vec![amount]);
        }
        if n % 1000 == 0 {
            report.push_str(&name);
            report.push(':');
            report.push_str(&format!("{};", amount));
        }
        n += 1;
    }
    let mut parts: Vec<String> = Vec::new();
    for city in &order {
        let xs = &groups[city];
        let total: i64 = xs.iter().sum();
        parts.push(format!("{}={}/{}", city, xs.len(), total));
    }
    println!("{}", parts.join(", "));
    println!("{} {} {} {} {}", found, digits, long_names, report.len(), &report[0..60]);
}
