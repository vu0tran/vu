// Twin of expr.vu: an expression-tree enum with Box children.
enum Expr { Num(i64), Var, Add(Box<Expr>, Box<Expr>), Mul(Box<Expr>, Box<Expr>), Neg(Box<Expr>) }
use Expr::*;

fn build(seed: &mut i64, d: i64) -> Expr {
    *seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    let k = ((*seed as u64) >> 40) as i64 % 8;
    if d == 0 || k == 0 {
        if k % 2 == 0 { return Var; }
        return Num(((*seed as u64) >> 20) as i64 % 10);
    }
    if k < 4 { let a = build(seed, d - 1); let b = build(seed, d - 1); return Add(Box::new(a), Box::new(b)); }
    if k < 7 { let a = build(seed, d - 1); let b = build(seed, d - 1); return Mul(Box::new(a), Box::new(b)); }
    Neg(Box::new(build(seed, d - 1)))
}

fn num(e: &Expr) -> i64 { if let Num(v) = e { *v } else { -1 } }

fn fold(e: &Expr) -> Expr {
    match e {
        Num(v) => Num(*v),
        Var => Var,
        Add(a, b) => {
            let x = fold(a); let y = fold(b);
            let (p, q) = (num(&x), num(&y));
            if p >= 0 && q >= 0 { Num((p + q) % 1000003) } else { Add(Box::new(x), Box::new(y)) }
        }
        Mul(a, b) => {
            let x = fold(a); let y = fold(b);
            let (p, q) = (num(&x), num(&y));
            if p >= 0 && q >= 0 { Num((p * q) % 1000003) } else { Mul(Box::new(x), Box::new(y)) }
        }
        Neg(a) => {
            let x = fold(a);
            let p = num(&x);
            if p >= 0 { Num((1000003 - p) % 1000003) } else { Neg(Box::new(x)) }
        }
    }
}

fn eval(e: &Expr, x: i64) -> i64 {
    match e {
        Num(v) => *v,
        Var => x,
        Add(a, b) => (eval(a, x) + eval(b, x)) % 1000003,
        Mul(a, b) => (eval(a, x) * eval(b, x)) % 1000003,
        Neg(a) => (1000003 - eval(a, x)) % 1000003,
    }
}

fn size(e: &Expr) -> i64 {
    match e { Num(_) | Var => 1, Add(a, b) | Mul(a, b) => 1 + size(a) + size(b), Neg(a) => 1 + size(a) }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: i64 = a.get(1).and_then(|s| s.parse().ok()).unwrap_or(3000);
    let d: i64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(14);
    let mut seed = 42i64;
    let mut total = 0i64;
    for i in 0..n {
        let e = build(&mut seed, d);
        let f = fold(&e);
        total = (total + size(&e) + size(&f) + eval(&f, i)) % 1000000007;
    }
    println!("{}", total);
}
