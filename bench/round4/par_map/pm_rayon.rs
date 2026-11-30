// pm.vu in Rust with rayon: the same maps and filters as par_iter, collected in order (a Cargo
// project with rayon = "1.5"; run.sh builds it offline from the registry).
//   pm KERNEL N REPS
use rayon::prelude::*;
use std::env;

fn steps(n: i64) -> i64 {
    let mut x = n;
    let mut c = 0;
    while x != 1 {
        x = if x % 2 == 0 { x / 2 } else { 3 * x + 1 };
        c += 1;
    }
    c
}

fn is_prime(n: i64) -> bool {
    if n < 2 {
        return false;
    }
    if n % 2 == 0 {
        return n == 2;
    }
    let mut d = 3;
    while d * d <= n {
        if n % d == 0 {
            return false;
        }
        d += 2;
    }
    true
}

fn collatz(n: i64) -> Vec<i64> {
    (1..=n).into_par_iter().map(steps).collect()
}

fn primes(n: i64) -> Vec<i64> {
    (0..n).into_par_iter().filter(|&i| is_prime(i)).collect()
}

fn strs(xs: &[i64]) -> Vec<String> {
    xs.par_iter().map(|&x| format!("{}:{}", x, x * x % 977)).collect()
}

fn cheap(xs: &[i64]) -> Vec<i64> {
    xs.par_iter().map(|&x| x * 3 + 1).collect()
}

fn ck(xs: &[i64]) -> i64 {
    xs.iter().fold(0, |s, &v| (s * 31 + v) % 1000000007)
}

fn main() {
    let a: Vec<String> = env::args().collect();
    let kernel = a.get(1).map(|s| s.as_str()).unwrap_or("collatz").to_string();
    let n: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(1000000);
    let reps: i64 = a.get(3).and_then(|s| s.parse().ok()).unwrap_or(1);
    let xs: Vec<i64> = (0..n).map(|i| i * 7 + 3).collect();
    let mut total = 0i64;
    for _ in 0..reps {
        let c = match kernel.as_str() {
            "collatz" => ck(&collatz(n)),
            "primes" => ck(&primes(n)),
            "strs" => strs(&xs).iter().fold(0, |s, t| {
                (s * 31 + t.len() as i64 + *t.as_bytes().last().unwrap() as i64) % 1000000007
            }),
            _ => ck(&cheap(&xs)),
        };
        total = (total + c) % 1000000007;
    }
    println!("{} {} {}: {}", kernel, n, reps, total);
}
