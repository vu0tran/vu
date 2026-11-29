// The fastest Rust with std we wrote: each piece pushed straight onto the output, no temporary.
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a.get(1).map(|s| s.parse().unwrap()).unwrap_or(2000000);
    let names: Vec<String> = (0..100).map(|i| format!("item{}", i)).collect();
    let mut out = String::new();
    for i in 0..n {
        let name = &names[i % 100];
        out.push_str(name);
        out.push(',');
        out.push_str(name);
        out.push(';');
        out.push_str(name);
        out.push('\n');
    }
    println!("{} {}", out.len(), &out[out.len() - 9..out.len() - 1]);
}
