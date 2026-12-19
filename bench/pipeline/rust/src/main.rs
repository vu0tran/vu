// The order-processing pipeline benchmark: reference implementation.
// bench/pipeline/SPEC.md is the definition; this program follows it section by section.
//   pipeline [N] [--stages] [--report] [--threads T] [--dump DIR]
// --dump writes the generated input texts into DIR; PIPELINE_TIME=1 prints each stage's time.

use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap, HashMap, HashSet};
use std::fmt::Write as _;

// ---------------------------------------------------------------- constants (SPEC section 2)

const NUM_PRODUCTS: usize = 50_000;
const NUM_NODES: usize = 300;
const NUM_HUBS: usize = 10;
const NUM_RULES: usize = 300;
const FIRST_DAY: i64 = 19_723; // 2024-01-01
const NUM_DAYS: u64 = 731;
const MAX_N: usize = 4_000_000;

const REGIONS: [&str; 6] = ["NA", "EU", "APAC", "LATAM", "MEA", "OCE"];
const STATUSES: [&str; 6] = ["pending", "paid", "shipped", "delivered", "cancelled", "refunded"];
const PAYMENTS: [&str; 5] = ["card", "paypal", "bank", "cod", "giftcard"];
const CATEGORIES: [&str; 20] = [
    "books", "music", "video", "games", "toys", "garden", "tools", "kitchen", "bath", "bedding",
    "office", "pets", "sports", "outdoor", "auto", "beauty", "health", "grocery", "baby", "electronics",
];
const CITIES: [&str; 24] = [
    "Springfield", "Riverside", "Fairview", "Georgetown", "Salem", "Madison", "Clinton", "Franklin",
    "Greenville", "Bristol", "Oxford", "Arlington", "Ashland", "Burlington", "Manchester", "Milton",
    "Newport", "Dover", "Lake Forest", "San Marco", "Port Royal", "New Haven", "Glen Ellyn", "El Paso",
];
const STREETS: [&str; 16] = [
    "Oak", "Maple", "Pine", "Cedar", "Elm", "Washington", "Lake", "Hill", "Park", "Main", "Church",
    "River", "Sunset", "Highland", "Mill", "Spring",
];
const SUFFIXES: [&str; 5] = ["St", "Ave", "Rd", "Blvd", "Ln"];
const COUPONS: [&str; 6] = ["SAVE5", "SAVE10", "SAVE20", "FREESHIP", "VIP", "WELCOME"];
const OPS: [&str; 6] = ["<", "<=", ">", ">=", "==", "!="];
const REJECTS: [&str; 7] =
    ["bad_json", "bad_date", "bad_field", "bad_sku", "unknown_sku", "bad_qty", "bad_address"];
const STAGE_NAMES: [&str; 10] =
    ["generate", "parse", "validate", "group", "rank", "graph", "stats", "text", "rules", "output"];

// ---------------------------------------------------------------- PRNG and checksums (section 1)

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: u64) -> u64 {
        (self.next() >> 1) % n
    }
    fn pick<T: Copy>(&mut self, xs: &[T]) -> T {
        xs[self.below(xs.len() as u64) as usize]
    }
}

const FNV_OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
const FNV_PRIME: u64 = 0x0000_0100_0000_01b3;

fn fnv_update(mut h: u64, bytes: &[u8]) -> u64 {
    for &b in bytes {
        h ^= b as u64;
        h = h.wrapping_mul(FNV_PRIME);
    }
    h
}

fn fnv(bytes: &[u8]) -> u64 {
    fnv_update(FNV_OFFSET, bytes)
}

/// A stage's checksum: FNV-1a 64 over the values fed to it, each as text followed by ';'.
struct Digest {
    h: u64,
    buf: String,
}

impl Digest {
    fn new() -> Self {
        Digest { h: FNV_OFFSET, buf: String::new() }
    }
    fn text(&mut self, s: &str) {
        self.h = fnv_update(self.h, s.as_bytes());
        self.h = fnv_update(self.h, b";");
    }
    fn int(&mut self, x: i64) {
        self.buf.clear();
        write!(self.buf, "{}", x).unwrap();
        self.h = fnv_update(self.h, self.buf.as_bytes());
        self.h = fnv_update(self.h, b";");
    }
    fn hex(&mut self, x: u64) {
        self.buf.clear();
        write!(self.buf, "{:016x}", x).unwrap();
        self.h = fnv_update(self.h, self.buf.as_bytes());
        self.h = fnv_update(self.h, b";");
    }
}

// ---------------------------------------------------------------- dates (section 3)

fn days_from_civil(y: i64, m: i64, d: i64) -> i64 {
    let y = if m <= 2 { y - 1 } else { y };
    let era = if y >= 0 { y } else { y - 399 } / 400;
    let yoe = y - era * 400;
    let doy = (153 * (if m > 2 { m - 3 } else { m + 9 }) + 2) / 5 + d - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146_097 + doe - 719_468
}

fn civil_from_days(z: i64) -> (i64, i64, i64) {
    let z = z + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (if m <= 2 { y + 1 } else { y }, m, d)
}

fn is_leap(y: i64) -> bool {
    (y % 4 == 0 && y % 100 != 0) || y % 400 == 0
}

fn days_in_month(y: i64, m: i64) -> i64 {
    match m {
        2 => if is_leap(y) { 29 } else { 28 },
        4 | 6 | 9 | 11 => 30,
        _ => 31,
    }
}

fn write_date(out: &mut String, day: i64) {
    let (y, m, d) = civil_from_days(day);
    write!(out, "{:04}-{:02}-{:02}", y, m, d).unwrap();
}

// ---------------------------------------------------------------- stage 0: generate (section 4)

struct Inputs {
    catalog: String,
    orders: String,
    graph: String,
    rules: String,
}

fn gen_catalog() -> (String, Vec<String>) {
    let mut rng = Rng(101);
    let mut seen = HashSet::new();
    let mut skus = Vec::with_capacity(NUM_PRODUCTS);
    let mut out = String::from("sku,category,price_cents,weight_g,warehouse\n");
    for _ in 0..NUM_PRODUCTS {
        let sku = loop {
            let a = (b'A' + rng.below(25) as u8) as char;
            let b = (b'A' + rng.below(26) as u8) as char;
            let s = format!("{}{}-{:05}", a, b, rng.below(100_000));
            if seen.insert(s.clone()) {
                break s;
            }
        };
        let category = rng.below(20) as usize;
        let weight = 50 + rng.below(20_000);
        let price = 199 + weight / 4 + rng.below(5000);
        let warehouse = 10 + rng.below(290);
        writeln!(out, "{},{},{},{},{}", sku, CATEGORIES[category], price, weight, warehouse).unwrap();
        skus.push(sku);
    }
    (out, skus)
}

/// One order's content, drawn from its body generator (SPEC 4.3).
struct Body {
    customer: u64,
    day: i64,
    sec: u64,
    region: &'static str,
    house: u64,
    street: &'static str,
    suffix: &'static str,
    apt: Option<u64>,
    city: &'static str,
    zip5: u64,
    plus4: Option<u64>,
    status: &'static str,
    payment: &'static str,
    items: Vec<(usize, i64)>,
    coupon: Option<&'static str>,
}

fn gen_body(rng: &mut Rng, customers: u64) -> Body {
    let customer = 1 + rng.below(customers);
    let day = FIRST_DAY + rng.below(NUM_DAYS) as i64;
    let sec = rng.below(86_400);
    let region = rng.pick(&REGIONS);
    let house = 1 + rng.below(9999);
    let street = rng.pick(&STREETS);
    let suffix = rng.pick(&SUFFIXES);
    let apt = if rng.below(100) < 20 { Some(1 + rng.below(500)) } else { None };
    let city = rng.pick(&CITIES);
    let zip5 = rng.below(100_000);
    let plus4 = if rng.below(100) < 25 { Some(rng.below(10_000)) } else { None };
    let s = rng.below(100);
    let status = STATUSES[[10, 25, 55, 85, 93, 100].iter().position(|&t| s < t).unwrap()];
    let payment = rng.pick(&PAYMENTS);
    let n = 1 + rng.below(5);
    let mut items = Vec::with_capacity(n as usize);
    for _ in 0..n {
        let p = if rng.below(2) == 0 { rng.below(1000) } else { rng.below(NUM_PRODUCTS as u64) };
        let qty = if rng.below(20) == 0 { 5 + rng.below(46) } else { 1 + rng.below(4) };
        items.push((p as usize, qty as i64));
    }
    let coupon = if rng.below(100) < 30 { Some(rng.pick(&COUPONS)) } else { None };
    Body { customer, day, sec, region, house, street, suffix, apt, city, zip5, plus4, status, payment, items, coupon }
}

/// Writes order i's line (without the newline) into `line` (SPEC 4.3 and 4.4).
fn gen_order(i: usize, customers: u64, skus: &[String], line: &mut String) {
    let iu = i as u64;
    let mut a = Rng(10_000_000 + 2 * iu);
    let mut src = iu;
    if a.below(1000) < 8 && i > 0 {
        src = iu - 1 - a.below(iu.min(1000));
    }
    let malformed = if a.below(1000) < 12 { Some(a.below(8)) } else { None };
    let mut body = gen_body(&mut Rng(10_000_001 + 2 * src), customers);
    // the malformation's own draws, and what it changes
    let mut date_fault = None;
    let mut sku_fault = None; // (item, lowercase?)
    let mut postal_fault = None; // 0: no postal code, 1: four digits
    match malformed {
        Some(2) => date_fault = Some(a.below(4)),
        Some(3) => match a.below(3) {
            0 => body.region = "XX",
            1 => body.status = "lost",
            _ => body.payment = "barter",
        },
        Some(4) => sku_fault = Some((a.below(body.items.len() as u64) as usize, true)),
        Some(5) => sku_fault = Some((a.below(body.items.len() as u64) as usize, false)),
        Some(6) => {
            let k = a.below(body.items.len() as u64) as usize;
            body.items[k].1 = -(a.below(5) as i64);
        }
        Some(7) => postal_fault = Some(a.below(2)),
        _ => {}
    }
    line.clear();
    write!(line, "{{\"id\":{},\"customer\":{},\"ts\":\"", i + 1, body.customer).unwrap();
    let ts = line.len();
    let (y, m, d) = civil_from_days(body.day);
    let sec = body.sec;
    write!(line, "{:04}-{:02}-{:02}T{:02}:{:02}:{:02}Z", y, m, d, sec / 3600, sec / 60 % 60, sec % 60).unwrap();
    match date_fault {
        Some(0) => line.replace_range(ts + 5..ts + 7, "13"),
        Some(1) => line.replace_range(ts + 8..ts + 10, "32"),
        Some(2) => line.replace_range(ts..ts + 10, "2025-02-29"),
        Some(_) => line.replace_range(ts + 10..ts + 11, " "),
        None => {}
    }
    write!(line, "\",\"region\":\"{}\",\"address\":\"{} {} {}", body.region, body.house, body.street, body.suffix).unwrap();
    if let Some(apt) = body.apt {
        write!(line, ", Apt {}", apt).unwrap();
    }
    write!(line, ", {}", body.city).unwrap();
    match postal_fault {
        Some(0) => {}
        Some(_) => write!(line, " {:04}", body.zip5 / 10).unwrap(),
        None => {
            write!(line, " {:05}", body.zip5).unwrap();
            if let Some(p) = body.plus4 {
                write!(line, "-{:04}", p).unwrap();
            }
        }
    }
    write!(line, "\",\"status\":\"{}\",\"payment\":\"{}\",\"items\":[", body.status, body.payment).unwrap();
    for (k, &(p, qty)) in body.items.iter().enumerate() {
        if k > 0 {
            line.push(',');
        }
        line.push_str("{\"sku\":\"");
        let sku = &skus[p];
        match sku_fault {
            Some((j, true)) if j == k => line.push_str(&sku.to_ascii_lowercase()),
            Some((j, false)) if j == k => {
                line.push('Z');
                line.push_str(&sku[1..]);
            }
            _ => line.push_str(sku),
        }
        write!(line, "\",\"qty\":{}}}", qty).unwrap();
    }
    line.push(']');
    if let Some(c) = body.coupon {
        write!(line, ",\"coupon\":\"{}\"", c).unwrap();
    }
    line.push('}');
    match malformed {
        Some(0) => line.truncate(line.len() / 2),
        Some(1) => line.push('}'),
        _ => {}
    }
}

fn gen_graph() -> String {
    let mut rng = Rng(202);
    let mut out = String::new();
    for v in 1..NUM_NODES as u64 {
        let u = rng.below(v);
        let cost = 1 + rng.below(100);
        writeln!(out, "road {} {} {}", u, v, cost).unwrap();
    }
    for _ in 0..900 {
        let u = rng.below(NUM_NODES as u64);
        let mut v = rng.below(NUM_NODES as u64);
        if u == v {
            v = (v + 1) % NUM_NODES as u64;
        }
        let cost = 1 + rng.below(100);
        writeln!(out, "road {} {} {}", u, v, cost).unwrap();
    }
    let mut perm: Vec<usize> = (0..NUM_NODES).collect();
    for i in (1..NUM_NODES).rev() {
        let j = rng.below(i as u64 + 1) as usize;
        perm.swap(i, j);
    }
    for _ in 0..600 {
        let a = rng.below(NUM_NODES as u64) as usize;
        let mut b = rng.below(NUM_NODES as u64) as usize;
        if a == b {
            b = (b + 1) % NUM_NODES;
        }
        writeln!(out, "dep {} {}", perm[a.min(b)], perm[a.max(b)]).unwrap();
    }
    out
}

fn gen_leaf(rng: &mut Rng, out: &mut String) {
    match rng.below(11) {
        0 => {
            let op = rng.pick(&OPS);
            write!(out, "total {} {}", op, 100 * (5 + rng.below(300))).unwrap()
        }
        1 => {
            let op = rng.pick(&OPS);
            write!(out, "qty {} {}", op, 1 + rng.below(12)).unwrap()
        }
        2 => {
            let op = rng.pick(&OPS);
            write!(out, "weight / 1000 {} {}", op, rng.below(60)).unwrap()
        }
        3 => {
            let op = rng.pick(&OPS);
            write!(out, "ship * 2 + items {} {}", op, rng.below(4000)).unwrap()
        }
        4 => write!(out, "dow == {}", rng.below(7)).unwrap(),
        5 => {
            let c = rng.below(7) as usize;
            if c < 6 {
                write!(out, "coupon == \"{}\"", COUPONS[c]).unwrap()
            } else {
                out.push_str("coupon != \"\"")
            }
        }
        6 => {
            let op = rng.pick(&OPS);
            write!(out, "hour {} {}", op, rng.below(24)).unwrap()
        }
        7 => write!(out, "(total - maxline) % 7 == {}", rng.below(7)).unwrap(),
        8 => write!(out, "status != \"{}\"", rng.pick(&STATUSES)).unwrap(),
        9 => {
            let lit = 100 * rng.below(300);
            let op = rng.pick(&OPS);
            write!(out, "-total + {} {} customer % 1000", lit, op).unwrap()
        }
        _ => write!(out, "city == \"{}\"", rng.pick(&CITIES)).unwrap(),
    }
}

fn gen_cond(rng: &mut Rng, depth: u32, out: &mut String) {
    if depth >= 2 {
        return gen_leaf(rng, out);
    }
    match rng.below(10) {
        0 | 1 | 2 => {
            out.push('(');
            gen_cond(rng, depth + 1, out);
            out.push_str(" and ");
            gen_cond(rng, depth + 1, out);
            out.push(')');
        }
        3 | 4 => {
            out.push('(');
            gen_cond(rng, depth + 1, out);
            out.push_str(" or ");
            gen_cond(rng, depth + 1, out);
            out.push(')');
        }
        5 => {
            out.push_str("not ");
            gen_cond(rng, depth + 1, out);
        }
        _ => gen_leaf(rng, out),
    }
}

fn gen_rules() -> String {
    let mut rng = Rng(303);
    let mut out = String::new();
    for id in 1..=NUM_RULES {
        let region = rng.pick(&REGIONS);
        let payment = rng.pick(&PAYMENTS);
        let (kind, amount) = if rng.below(10) < 7 {
            ("discount", 5 * (1 + rng.below(20)))
        } else {
            ("fraud", 5 * (1 + rng.below(10)))
        };
        write!(out, "rule {} {} {} {} {}: ", id, region, payment, kind, amount).unwrap();
        gen_leaf(&mut rng, &mut out);
        out.push_str(" and ");
        gen_cond(&mut rng, 0, &mut out);
        out.push('\n');
    }
    out
}

fn generate(n: usize) -> Inputs {
    let (catalog, skus) = gen_catalog();
    let customers = 100 + n as u64 / 10;
    let mut orders = String::with_capacity(n * 260);
    let mut line = String::new();
    for i in 0..n {
        gen_order(i, customers, &skus, &mut line);
        orders.push_str(&line);
        orders.push('\n');
    }
    Inputs { catalog, orders, graph: gen_graph(), rules: gen_rules() }
}

// ---------------------------------------------------------------- stage 1: parse (section 5)

struct Product {
    sku: String,
    category: usize,
    price: i64,
    weight: i64,
    warehouse: usize,
}

fn parse_catalog(text: &str) -> Vec<Product> {
    text.lines()
        .skip(1)
        .map(|line| {
            let f: Vec<&str> = line.split(',').collect();
            Product {
                sku: f[0].to_string(),
                category: CATEGORIES.iter().position(|&c| c == f[1]).expect("category"),
                price: f[2].parse().unwrap(),
                weight: f[3].parse().unwrap(),
                warehouse: f[4].parse().unwrap(),
            }
        })
        .collect()
}

/// A strict parser for the JSON subset the orders use (SPEC 5.2): objects, arrays, strings
/// without escapes, and integers; no whitespace.
struct JsonParser<'a> {
    src: &'a str,
    pos: usize,
}

impl<'a> JsonParser<'a> {
    fn peek(&self) -> Option<u8> {
        self.src.as_bytes().get(self.pos).copied()
    }
    fn eat(&mut self, c: u8) -> Option<()> {
        if self.peek() == Some(c) {
            self.pos += 1;
            Some(())
        } else {
            None
        }
    }
    fn string(&mut self) -> Option<&'a str> {
        self.eat(b'"')?;
        let start = self.pos;
        loop {
            match self.peek()? {
                b'"' => break,
                b'\\' => return None,
                c if c < 0x20 => return None,
                _ => self.pos += 1,
            }
        }
        let s = &self.src[start..self.pos];
        self.pos += 1;
        Some(s)
    }
    fn int(&mut self) -> Option<i64> {
        let neg = self.eat(b'-').is_some();
        let start = self.pos;
        let mut x: i64 = 0;
        while let Some(c @ b'0'..=b'9') = self.peek() {
            x = x.checked_mul(10)?.checked_add((c - b'0') as i64)?;
            self.pos += 1;
        }
        if self.pos == start {
            return None;
        }
        Some(if neg { -x } else { x })
    }
    /// Calls `field` for each key of an object, which must parse that key's value.
    fn object(&mut self, mut field: impl FnMut(&mut Self, &'a str) -> Option<()>) -> Option<()> {
        self.eat(b'{')?;
        if self.eat(b'}').is_some() {
            return Some(());
        }
        loop {
            let key = self.string()?;
            self.eat(b':')?;
            field(self, key)?;
            if self.eat(b',').is_none() {
                return self.eat(b'}');
            }
        }
    }
    /// Calls `item` for each element of an array, which must parse it.
    fn array(&mut self, mut item: impl FnMut(&mut Self) -> Option<()>) -> Option<()> {
        self.eat(b'[')?;
        if self.eat(b']').is_some() {
            return Some(());
        }
        loop {
            item(self)?;
            if self.eat(b',').is_none() {
                return self.eat(b']');
            }
        }
    }
    /// Skips any value of the subset (for keys an order doesn't use).
    fn skip(&mut self) -> Option<()> {
        match self.peek()? {
            b'{' => self.object(|p, _| p.skip()),
            b'[' => self.array(|p| p.skip()),
            b'"' => self.string().map(|_| ()),
            _ => self.int().map(|_| ()),
        }
    }
}

/// An order line that parsed: the JSON subset, with every field of the right type.
struct RawOrder<'a> {
    id: i64,
    customer: i64,
    ts: &'a str,
    region: &'a str,
    address: &'a str,
    status: &'a str,
    payment: &'a str,
    items: Vec<(&'a str, i64)>,
    coupon: Option<&'a str>,
}

fn parse_order(line: &str) -> Option<RawOrder<'_>> {
    let mut p = JsonParser { src: line, pos: 0 };
    let (mut id, mut customer, mut ts, mut region, mut address, mut status, mut payment, mut items, mut coupon) =
        (None, None, None, None, None, None, None, None, None);
    p.object(|p, key| {
        match key {
            "id" => id = Some(p.int()?),
            "customer" => customer = Some(p.int()?),
            "ts" => ts = Some(p.string()?),
            "region" => region = Some(p.string()?),
            "address" => address = Some(p.string()?),
            "status" => status = Some(p.string()?),
            "payment" => payment = Some(p.string()?),
            "coupon" => coupon = Some(p.string()?),
            "items" => {
                let mut list = Vec::new();
                p.array(|p| {
                    let (mut sku, mut qty) = (None, None);
                    p.object(|p, key| {
                        match key {
                            "sku" => sku = Some(p.string()?),
                            "qty" => qty = Some(p.int()?),
                            _ => p.skip()?,
                        }
                        Some(())
                    })?;
                    list.push((sku?, qty?));
                    Some(())
                })?;
                items = Some(list);
            }
            _ => p.skip()?,
        }
        Some(())
    })?;
    if p.pos != line.len() {
        return None;
    }
    let items = items?;
    if items.is_empty() {
        return None;
    }
    Some(RawOrder {
        id: id?,
        customer: customer?,
        ts: ts?,
        region: region?,
        address: address?,
        status: status?,
        payment: payment?,
        items,
        coupon,
    })
}

// ---------------------------------------------------------------- stage 2: validate (section 6)

/// Day number and second of the day of `YYYY-MM-DDTHH:MM:SSZ`, if it is a real moment.
fn parse_ts(s: &str) -> Option<(i64, i64)> {
    let b = s.as_bytes();
    if b.len() != 20 {
        return None;
    }
    for (i, &c) in b.iter().enumerate() {
        let ok = match i {
            4 | 7 => c == b'-',
            10 => c == b'T',
            13 | 16 => c == b':',
            19 => c == b'Z',
            _ => c.is_ascii_digit(),
        };
        if !ok {
            return None;
        }
    }
    let num = |a: usize, z: usize| s[a..z].parse::<i64>().unwrap();
    let (y, mo, d, h, mi, se) = (num(0, 4), num(5, 7), num(8, 10), num(11, 13), num(14, 16), num(17, 19));
    if !(1..=12).contains(&mo) || d < 1 || d > days_in_month(y, mo) || h > 23 || mi > 59 || se > 59 {
        return None;
    }
    Some((days_from_civil(y, mo, d), h * 3600 + mi * 60 + se))
}

/// The SKU pattern `[A-Z]{2}-[0-9]{5}`, matched against the whole string.
fn sku_ok(s: &str) -> bool {
    let b = s.as_bytes();
    b.len() == 8
        && b[0].is_ascii_uppercase()
        && b[1].is_ascii_uppercase()
        && b[2] == b'-'
        && b[3..].iter().all(|c| c.is_ascii_digit())
}

/// The address pattern `, ([A-Z][a-z]+(?: [A-Z][a-z]+)*) ([0-9]{5}(?:-[0-9]{4})?)$`:
/// the city and postal code, or None when the address doesn't match.
fn split_address(a: &str) -> Option<(&str, &str)> {
    let b = a.as_bytes();
    let n = b.len();
    let digits = |r: std::ops::Range<usize>| b[r].iter().all(|c| c.is_ascii_digit());
    let plen = if n >= 11 && b[n - 5] == b'-' && digits(n - 4..n) && digits(n - 10..n - 5) {
        10
    } else if n >= 6 && digits(n - 5..n) {
        5
    } else {
        return None;
    };
    if b[n - plen - 1] != b' ' {
        return None;
    }
    let head = &a[..n - plen - 1];
    let city = &head[head.rfind(", ")? + 2..];
    let words_ok = !city.is_empty()
        && city.split(' ').all(|w| {
            let wb = w.as_bytes();
            wb.len() >= 2 && wb[0].is_ascii_uppercase() && wb[1..].iter().all(|c| c.is_ascii_lowercase())
        });
    if !words_ok {
        return None;
    }
    Some((city, &a[n - plen..]))
}

#[derive(Clone, Copy)]
struct Line {
    product: usize,
    qty: i64,
}

struct Order<'a> {
    id: i64,
    customer: i64,
    day: i64,
    sec: i64,
    region: usize,
    status: usize,
    payment: usize,
    city: &'a str,
    postal: &'a str,
    lines: Vec<Line>,
    coupon: Option<&'a str>,
    // derived from the catalog (section 7)
    subtotal: i64,
    weight: i64,
    qty: i64,
    maxline: i64,
    ship: i64, // section 10
}

impl Order<'_> {
    fn billable(&self) -> bool {
        (1..=3).contains(&self.status)
    }
}

fn validate<'a>(raw: &RawOrder<'a>, products: &[Product], by_sku: &HashMap<&str, usize>) -> Result<Order<'a>, usize> {
    let (day, sec) = parse_ts(raw.ts).ok_or(1usize)?;
    let region = REGIONS.iter().position(|&r| r == raw.region).ok_or(2usize)?;
    let status = STATUSES.iter().position(|&r| r == raw.status).ok_or(2usize)?;
    let payment = PAYMENTS.iter().position(|&r| r == raw.payment).ok_or(2usize)?;
    if !raw.items.iter().all(|(sku, _)| sku_ok(sku)) {
        return Err(3);
    }
    let lines = raw
        .items
        .iter()
        .map(|&(sku, qty)| by_sku.get(sku).map(|&product| Line { product, qty }))
        .collect::<Option<Vec<_>>>()
        .ok_or(4usize)?;
    if lines.iter().any(|l| l.qty < 1) {
        return Err(5);
    }
    let (city, postal) = split_address(raw.address).ok_or(6usize)?;
    let mut o = Order {
        id: raw.id,
        customer: raw.customer,
        day,
        sec,
        region,
        status,
        payment,
        city,
        postal,
        lines,
        coupon: raw.coupon,
        subtotal: 0,
        weight: 0,
        qty: 0,
        maxline: 0,
        ship: 0,
    };
    for l in &o.lines {
        let p = &products[l.product];
        o.subtotal += p.price * l.qty;
        o.weight += p.weight * l.qty;
        o.qty += l.qty;
        o.maxline = o.maxline.max(p.price * l.qty);
    }
    Ok(o)
}

// ---------------------------------------------------------------- stages 3 and 6: per region (sections 8, 11)

#[derive(Default)]
struct RegionGroups {
    billable: i64,
    revenue: i64,
    by_customer: HashMap<i64, i64>,
    by_day: HashMap<i64, i64>,
    by_cat_week: HashMap<(usize, i64), i64>,
}

fn group_region(orders: &[Order], idx: &[usize], products: &[Product]) -> RegionGroups {
    let mut g = RegionGroups::default();
    for &i in idx {
        let o = &orders[i];
        if !o.billable() {
            continue;
        }
        g.billable += 1;
        g.revenue += o.subtotal;
        *g.by_customer.entry(o.customer).or_insert(0) += o.subtotal;
        *g.by_day.entry(o.day).or_insert(0) += o.subtotal;
        let week = (o.day + 3) / 7;
        for l in &o.lines {
            let p = &products[l.product];
            *g.by_cat_week.entry((p.category, week)).or_insert(0) += p.price * l.qty;
        }
    }
    g
}

struct CatStats {
    n: i64,
    sum: i64,
    mean_micro: i64,
    variance: i64,
    std_milli: i64,
    median: i64,
}

fn stats_region(orders: &[Order], idx: &[usize], products: &[Product]) -> Vec<Option<CatStats>> {
    let mut by_cat: Vec<Vec<i64>> = vec![Vec::new(); CATEGORIES.len()];
    for &i in idx {
        let o = &orders[i];
        if !o.billable() {
            continue;
        }
        for l in &o.lines {
            let p = &products[l.product];
            by_cat[p.category].push(p.price * l.qty);
        }
    }
    by_cat
        .into_iter()
        .map(|mut xs| {
            if xs.is_empty() {
                return None;
            }
            let n = xs.len() as i64;
            let sum: i64 = xs.iter().sum();
            let sumsq: i64 = xs.iter().map(|x| x * x).sum();
            let (a, b, c) = (sum as f64, sumsq as f64, n as f64);
            let var = (b - a * a / c) / c;
            xs.sort_unstable();
            let k = xs.len() / 2;
            let median = if xs.len() % 2 == 1 { xs[k] } else { (xs[k - 1] + xs[k]) / 2 };
            Some(CatStats {
                n,
                sum,
                mean_micro: sum * 1_000_000 / n,
                variance: var as i64,
                std_milli: (var.max(0.0).sqrt() * 1000.0) as i64,
                median,
            })
        })
        .collect()
}

/// Runs f once per region, on threads when threads > 1; results in region order.
fn per_region<T: Send>(threads: usize, f: impl Fn(usize) -> T + Sync) -> Vec<T> {
    if threads <= 1 {
        return (0..REGIONS.len()).map(&f).collect();
    }
    std::thread::scope(|s| {
        let handles: Vec<_> = (0..REGIONS.len()).map(|r| { let f = &f; s.spawn(move || f(r)) }).collect();
        handles.into_iter().map(|h| h.join().unwrap()).collect()
    })
}

// ---------------------------------------------------------------- stage 5: graph (section 10)

struct Graph {
    roads: Vec<Vec<(usize, i64)>>,
    deps: Vec<Vec<usize>>,
    indegree: Vec<usize>,
}

fn parse_graph(text: &str) -> Graph {
    let mut g = Graph { roads: vec![Vec::new(); NUM_NODES], deps: vec![Vec::new(); NUM_NODES], indegree: vec![0; NUM_NODES] };
    for line in text.lines() {
        let f: Vec<&str> = line.split(' ').collect();
        let u: usize = f[1].parse().unwrap();
        let v: usize = f[2].parse().unwrap();
        match f[0] {
            "road" => {
                let c: i64 = f[3].parse().unwrap();
                g.roads[u].push((v, c));
                g.roads[v].push((u, c));
            }
            _ => {
                g.deps[u].push(v);
                g.indegree[v] += 1;
            }
        }
    }
    g
}

fn topo_order(g: &Graph) -> Vec<usize> {
    let mut indeg = g.indegree.clone();
    let mut ready: BinaryHeap<Reverse<usize>> = (0..NUM_NODES).filter(|&v| indeg[v] == 0).map(Reverse).collect();
    let mut order = Vec::with_capacity(NUM_NODES);
    while let Some(Reverse(u)) = ready.pop() {
        order.push(u);
        for &v in &g.deps[u] {
            indeg[v] -= 1;
            if indeg[v] == 0 {
                ready.push(Reverse(v));
            }
        }
    }
    order
}

fn dijkstra(g: &Graph, src: usize) -> Vec<i64> {
    let mut dist = vec![i64::MAX; NUM_NODES];
    let mut heap = BinaryHeap::new();
    dist[src] = 0;
    heap.push(Reverse((0i64, src)));
    while let Some(Reverse((d, u))) = heap.pop() {
        if d > dist[u] {
            continue;
        }
        for &(v, c) in &g.roads[u] {
            if d + c < dist[v] {
                dist[v] = d + c;
                heap.push(Reverse((d + c, v)));
            }
        }
    }
    dist
}

// ---------------------------------------------------------------- stage 8: rules (section 13)

#[derive(Clone, Copy, PartialEq, Debug)]
enum Field {
    Total, Items, Qty, Weight, Ship, Hour, Dow, Customer, Maxline,
    Region, Status, Payment, Coupon, City,
}

const FIELDS: [(&str, Field); 14] = [
    ("total", Field::Total), ("items", Field::Items), ("qty", Field::Qty), ("weight", Field::Weight),
    ("ship", Field::Ship), ("hour", Field::Hour), ("dow", Field::Dow), ("customer", Field::Customer),
    ("maxline", Field::Maxline), ("region", Field::Region), ("status", Field::Status),
    ("payment", Field::Payment), ("coupon", Field::Coupon), ("city", Field::City),
];

#[derive(Clone, Copy, Debug)]
enum CmpOp {
    Eq, Ne, Lt, Le, Gt, Ge,
}

#[derive(Debug)]
enum Expr {
    Int(i64),
    Str(String),
    Field(Field),
    Neg(Box<Expr>),
    Arith(u8, Box<Expr>, Box<Expr>),
    Cmp(CmpOp, Box<Expr>, Box<Expr>),
    And(Box<Expr>, Box<Expr>),
    Or(Box<Expr>, Box<Expr>),
    Not(Box<Expr>),
}

#[derive(Debug, PartialEq)]
enum Tok {
    Int(i64),
    Str(String),
    Word(String),
    Sym(&'static str),
}

fn tokenize(s: &str) -> Vec<Tok> {
    const SYMS: [&str; 13] = ["==", "!=", "<=", ">=", "<", ">", "+", "-", "*", "/", "%", "(", ")"];
    let b = s.as_bytes();
    let mut toks = Vec::new();
    let mut i = 0;
    while i < b.len() {
        let c = b[i];
        if c == b' ' {
            i += 1;
        } else if c.is_ascii_digit() {
            let start = i;
            while i < b.len() && b[i].is_ascii_digit() {
                i += 1;
            }
            toks.push(Tok::Int(s[start..i].parse().unwrap()));
        } else if c == b'"' {
            let end = i + 1 + s[i + 1..].find('"').expect("unterminated string");
            toks.push(Tok::Str(s[i + 1..end].to_string()));
            i = end + 1;
        } else if c.is_ascii_lowercase() || c == b'_' {
            let start = i;
            while i < b.len() && (b[i].is_ascii_lowercase() || b[i] == b'_') {
                i += 1;
            }
            toks.push(Tok::Word(s[start..i].to_string()));
        } else {
            let sym = SYMS.iter().find(|sym| s[i..].starts_with(*sym)).expect("bad symbol");
            toks.push(Tok::Sym(sym));
            i += sym.len();
        }
    }
    toks
}

struct RuleParser {
    toks: Vec<Tok>,
    pos: usize,
}

impl RuleParser {
    fn peek_sym(&self) -> Option<&'static str> {
        match self.toks.get(self.pos) {
            Some(Tok::Sym(s)) => Some(s),
            _ => None,
        }
    }
    fn peek_word(&self, w: &str) -> bool {
        matches!(self.toks.get(self.pos), Some(Tok::Word(x)) if x == w)
    }
    fn or(&mut self) -> Expr {
        let mut e = self.and();
        while self.peek_word("or") {
            self.pos += 1;
            e = Expr::Or(Box::new(e), Box::new(self.and()));
        }
        e
    }
    fn and(&mut self) -> Expr {
        let mut e = self.not();
        while self.peek_word("and") {
            self.pos += 1;
            e = Expr::And(Box::new(e), Box::new(self.not()));
        }
        e
    }
    fn not(&mut self) -> Expr {
        if self.peek_word("not") {
            self.pos += 1;
            return Expr::Not(Box::new(self.not()));
        }
        let left = self.sum();
        match self.peek_sym() {
            Some(sym @ ("==" | "!=" | "<" | "<=" | ">" | ">=")) => {
                self.pos += 1;
                let op = match sym {
                    "==" => CmpOp::Eq,
                    "!=" => CmpOp::Ne,
                    "<" => CmpOp::Lt,
                    "<=" => CmpOp::Le,
                    ">" => CmpOp::Gt,
                    _ => CmpOp::Ge,
                };
                Expr::Cmp(op, Box::new(left), Box::new(self.sum()))
            }
            _ => left,
        }
    }
    fn sum(&mut self) -> Expr {
        let mut e = self.term();
        while let Some(op @ ("+" | "-")) = self.peek_sym() {
            self.pos += 1;
            e = Expr::Arith(op.as_bytes()[0], Box::new(e), Box::new(self.term()));
        }
        e
    }
    fn term(&mut self) -> Expr {
        let mut e = self.unary();
        while let Some(op @ ("*" | "/" | "%")) = self.peek_sym() {
            self.pos += 1;
            e = Expr::Arith(op.as_bytes()[0], Box::new(e), Box::new(self.unary()));
        }
        e
    }
    fn unary(&mut self) -> Expr {
        if self.peek_sym() == Some("-") {
            self.pos += 1;
            return Expr::Neg(Box::new(self.unary()));
        }
        let tok = std::mem::replace(&mut self.toks[self.pos], Tok::Sym(""));
        self.pos += 1;
        match tok {
            Tok::Int(x) => Expr::Int(x),
            Tok::Str(s) => Expr::Str(s),
            Tok::Word(w) => Expr::Field(FIELDS.iter().find(|(n, _)| *n == w).expect("unknown field").1),
            Tok::Sym("(") => {
                let e = self.or();
                assert_eq!(self.peek_sym(), Some(")"));
                self.pos += 1;
                e
            }
            t => panic!("unexpected token {:?}", t),
        }
    }
}

struct Rule {
    id: i64,
    region: usize,
    payment: usize,
    fraud: bool,
    amount: i64,
    cond: Expr,
}

fn parse_rules(text: &str) -> Vec<Rule> {
    text.lines()
        .map(|line| {
            let (head, cond) = line.split_once(": ").expect("rule header");
            let h: Vec<&str> = head.split(' ').collect();
            assert_eq!(h[0], "rule");
            let mut p = RuleParser { toks: tokenize(cond), pos: 0 };
            let e = p.or();
            assert_eq!(p.pos, p.toks.len(), "trailing tokens in rule");
            Rule {
                id: h[1].parse().unwrap(),
                region: REGIONS.iter().position(|&r| r == h[2]).unwrap(),
                payment: PAYMENTS.iter().position(|&r| r == h[3]).unwrap(),
                fraud: h[4] == "fraud",
                amount: h[5].parse().unwrap(),
                cond: e,
            }
        })
        .collect()
}

#[derive(Clone, Copy, PartialEq)]
enum Val<'a> {
    Int(i64),
    Str(&'a str),
    Bool(bool),
}

impl<'a> Val<'a> {
    fn int(self) -> i64 {
        if let Val::Int(x) = self { x } else { panic!("not an Int") }
    }
    fn bool(self) -> bool {
        if let Val::Bool(x) = self { x } else { panic!("not a Bool") }
    }
}

fn eval<'a>(e: &'a Expr, o: &Order<'a>) -> Val<'a> {
    match e {
        Expr::Int(x) => Val::Int(*x),
        Expr::Str(s) => Val::Str(s),
        Expr::Field(f) => match f {
            Field::Total => Val::Int(o.subtotal),
            Field::Items => Val::Int(o.lines.len() as i64),
            Field::Qty => Val::Int(o.qty),
            Field::Weight => Val::Int(o.weight),
            Field::Ship => Val::Int(o.ship),
            Field::Hour => Val::Int(o.sec / 3600),
            Field::Dow => Val::Int((o.day + 3) % 7),
            Field::Customer => Val::Int(o.customer),
            Field::Maxline => Val::Int(o.maxline),
            Field::Region => Val::Str(REGIONS[o.region]),
            Field::Status => Val::Str(STATUSES[o.status]),
            Field::Payment => Val::Str(PAYMENTS[o.payment]),
            Field::Coupon => Val::Str(o.coupon.unwrap_or("")),
            Field::City => Val::Str(o.city),
        },
        Expr::Neg(x) => Val::Int(-eval(x, o).int()),
        Expr::Arith(op, a, b) => {
            let (x, y) = (eval(a, o).int(), eval(b, o).int());
            Val::Int(match op {
                b'+' => x + y,
                b'-' => x - y,
                b'*' => x * y,
                b'/' => if y == 0 { 0 } else { x / y },
                _ => if y == 0 { 0 } else { x % y },
            })
        }
        Expr::Cmp(op, a, b) => {
            let ord = match (eval(a, o), eval(b, o)) {
                (Val::Int(x), Val::Int(y)) => x.cmp(&y),
                (Val::Str(x), Val::Str(y)) => x.as_bytes().cmp(y.as_bytes()),
                _ => panic!("comparison of different types"),
            };
            Val::Bool(match op {
                CmpOp::Eq => ord.is_eq(),
                CmpOp::Ne => ord.is_ne(),
                CmpOp::Lt => ord.is_lt(),
                CmpOp::Le => ord.is_le(),
                CmpOp::Gt => ord.is_gt(),
                CmpOp::Ge => ord.is_ge(),
            })
        }
        Expr::And(a, b) => Val::Bool(eval(a, o).bool() && eval(b, o).bool()),
        Expr::Or(a, b) => Val::Bool(eval(a, o).bool() || eval(b, o).bool()),
        Expr::Not(a) => Val::Bool(!eval(a, o).bool()),
    }
}

// ---------------------------------------------------------------- stage 7: invoices (section 12)

fn money(out: &mut String, cents: i64) {
    write!(out, "{}.{:02}", cents / 100, cents % 100).unwrap();
}

fn invoice(o: &Order, products: &[Product], out: &mut String) {
    out.clear();
    write!(out, "INVOICE\ncustomer: C{:07}\ndate: ", o.customer).unwrap();
    write_date(out, o.day);
    write!(
        out,
        "\nship to: {} {}\nregion: {}\npayment: {}\n",
        o.city,
        o.postal,
        REGIONS[o.region],
        PAYMENTS[o.payment]
    )
    .unwrap();
    for l in &o.lines {
        let p = &products[l.product];
        write!(out, "{} x{} @ ", p.sku, l.qty).unwrap();
        money(out, p.price);
        out.push_str(" = ");
        money(out, p.price * l.qty);
        out.push('\n');
    }
    out.push_str("subtotal: ");
    money(out, o.subtotal);
    out.push_str("\nshipping: ");
    money(out, o.ship);
    out.push_str("\ntotal: ");
    money(out, o.subtotal + o.ship);
    out.push('\n');
}

// ---------------------------------------------------------------- main

fn main() {
    let mut n = 1_000_000usize;
    let mut show_stages = false;
    let mut show_report = false;
    let mut dump: Option<String> = None;
    let mut threads = std::thread::available_parallelism().map(|x| x.get()).unwrap_or(1);
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut k = 0;
    while k < args.len() {
        match args[k].as_str() {
            "--stages" => show_stages = true,
            "--report" => show_report = true,
            "--dump" => {
                k += 1;
                dump = Some(args[k].clone());
            }
            "--threads" => {
                k += 1;
                threads = args[k].parse().expect("--threads T");
            }
            a => n = a.parse().expect("usage: pipeline [N] [--stages] [--report] [--threads T] [--dump DIR]"),
        }
        k += 1;
    }
    assert!((1..=MAX_N).contains(&n), "N must be 1..{}", MAX_N);
    let mut digests: Vec<Digest> = (0..10).map(|_| Digest::new()).collect();
    let show_time = std::env::var_os("PIPELINE_TIME").is_some();
    let mut clock = std::time::Instant::now();
    let mut lap = |what: &str| {
        if show_time {
            eprintln!("{:>10} {:7.3} s", what, clock.elapsed().as_secs_f64());
        }
        clock = std::time::Instant::now();
    };

    // stage 0: generate
    let input = generate(n);
    if let Some(dir) = &dump {
        for (name, text) in [("catalog.csv", &input.catalog), ("orders.jsonl", &input.orders), ("graph.txt", &input.graph), ("rules.txt", &input.rules)] {
            std::fs::write(std::path::Path::new(dir).join(name), text).expect("--dump: can't write");
        }
    }
    {
        let d = &mut digests[0];
        d.text(&input.catalog);
        d.text(&input.graph);
        d.text(&input.rules);
        d.int(input.orders.len() as i64);
        for (i, line) in input.orders.lines().enumerate() {
            if i % 1000 == 0 {
                d.text(line);
            }
        }
    }

    lap("generate");
    // stage 1: parse
    let products = parse_catalog(&input.catalog);
    let by_sku: HashMap<&str, usize> = products.iter().enumerate().map(|(i, p)| (p.sku.as_str(), i)).collect();
    let raw: Vec<Option<RawOrder>> = input.orders.lines().map(parse_order).collect();
    {
        let d = &mut digests[1];
        d.int(products.len() as i64);
        d.int(products.iter().map(|p| p.price).sum());
        d.int(products.iter().map(|p| p.weight).sum());
        d.int(products.iter().map(|p| p.warehouse as i64).sum());
        let ok: Vec<&RawOrder> = raw.iter().flatten().collect();
        d.int(raw.len() as i64);
        d.int(ok.len() as i64);
        d.int(ok.iter().map(|r| r.id).sum());
        d.int(ok.iter().map(|r| r.customer).sum());
        d.int(ok.iter().map(|r| r.items.len() as i64).sum());
        d.int(ok.iter().flat_map(|r| r.items.iter().map(|it| it.1)).sum());
        d.int(ok.iter().map(|r| r.address.len() as i64).sum());
        d.int(ok.iter().filter(|r| r.coupon.is_some()).count() as i64);
    }

    lap("parse");
    // stage 2: validate
    let mut rejects = [0i64; 7];
    let mut orders: Vec<Order> = Vec::with_capacity(n);
    for r in &raw {
        match r {
            None => rejects[0] += 1,
            Some(r) => match validate(r, &products, &by_sku) {
                Ok(o) => orders.push(o),
                Err(kind) => rejects[kind] += 1,
            },
        }
    }
    drop(raw);
    {
        let d = &mut digests[2];
        d.int(orders.len() as i64);
        for &c in &rejects {
            d.int(c);
        }
        d.int(orders.iter().map(|o| o.day).sum());
        d.int(orders.iter().map(|o| (o.day + 3) / 7).sum());
        d.int(orders.iter().map(|o| o.sec).sum());
        for r in 0..REGIONS.len() {
            d.int(orders.iter().filter(|o| o.region == r).count() as i64);
        }
        for s in 0..STATUSES.len() {
            d.int(orders.iter().filter(|o| o.status == s).count() as i64);
        }
        for p in 0..PAYMENTS.len() {
            d.int(orders.iter().filter(|o| o.payment == p).count() as i64);
        }
    }
    let mut by_region: Vec<Vec<usize>> = vec![Vec::new(); REGIONS.len()];
    for (i, o) in orders.iter().enumerate() {
        by_region[o.region].push(i);
    }

    lap("validate");
    // stage 5 first part: the graph, since stages 7 and 8 need each order's shipping cost
    let graph = parse_graph(&input.graph);
    let topo = topo_order(&graph);
    let dists: Vec<Vec<i64>> = (0..NUM_HUBS).map(|h| dijkstra(&graph, h)).collect();
    for o in orders.iter_mut() {
        o.ship = o
            .lines
            .iter()
            .map(|l| {
                let p = &products[l.product];
                dists[o.region][p.warehouse] * ((p.weight * l.qty + 999) / 1000)
            })
            .sum();
    }

    lap("graph");
    // stage 3: group, per region
    let groups = per_region(threads, |r| group_region(&orders, &by_region[r], &products));
    let mut by_customer: BTreeMap<i64, i64> = BTreeMap::new();
    let mut by_day: BTreeMap<i64, i64> = BTreeMap::new();
    let mut by_cat_week: BTreeMap<(usize, i64), i64> = BTreeMap::new();
    for g in &groups {
        for (&k, &v) in &g.by_customer {
            *by_customer.entry(k).or_insert(0) += v;
        }
        for (&k, &v) in &g.by_day {
            *by_day.entry(k).or_insert(0) += v;
        }
        for (&k, &v) in &g.by_cat_week {
            *by_cat_week.entry(k).or_insert(0) += v;
        }
    }
    {
        let d = &mut digests[3];
        for g in &groups {
            d.int(g.billable);
            d.int(g.revenue);
        }
        for (&c, &v) in &by_customer {
            d.int(c);
            d.int(v);
        }
        for (&day, &v) in &by_day {
            d.int(day);
            d.int(v);
        }
        for (&(c, w), &v) in &by_cat_week {
            d.int(c as i64);
            d.int(w);
            d.int(v);
        }
    }

    lap("group");
    // stage 4: rank
    let mut top_customers: Vec<(i64, i64)> = by_customer.iter().map(|(&c, &v)| (c, v)).collect();
    top_customers.sort_by_key(|&(c, v)| (Reverse(v), c));
    top_customers.truncate(100);
    let mut units = vec![0i64; products.len()];
    for o in orders.iter().filter(|o| o.billable()) {
        for l in &o.lines {
            units[l.product] += l.qty;
        }
    }
    let mut top_products: Vec<usize> = (0..products.len()).filter(|&p| units[p] > 0).collect();
    top_products.sort_by(|&a, &b| units[b].cmp(&units[a]).then_with(|| products[a].sku.cmp(&products[b].sku)));
    top_products.truncate(100);
    let mut sorted: Vec<(usize, i64, Reverse<i64>, i64)> =
        orders.iter().map(|o| (o.region, o.day, Reverse(o.subtotal), o.id)).collect();
    sorted.sort_unstable();
    {
        let d = &mut digests[4];
        for &(c, v) in &top_customers {
            d.int(c);
            d.int(v);
        }
        for &p in &top_products {
            d.text(&products[p].sku);
            d.int(units[p]);
        }
        for &(_, _, _, id) in &sorted {
            d.int(id);
        }
    }

    lap("rank");
    // stage 5: graph checksum
    let mut ship_by_region = [0i64; 6];
    let mut max_ship = (-1i64, 0i64);
    for o in &orders {
        ship_by_region[o.region] += o.ship;
        if o.ship > max_ship.0 {
            max_ship = (o.ship, o.id);
        }
    }
    {
        let d = &mut digests[5];
        for &v in &topo {
            d.int(v as i64);
        }
        for dist in &dists {
            for &x in dist {
                d.int(x);
            }
        }
        for &s in &ship_by_region {
            d.int(s);
        }
        d.int(max_ship.0);
        d.int(max_ship.1);
    }

    lap("ship");
    // stage 6: stats, per region
    let stats = per_region(threads, |r| stats_region(&orders, &by_region[r], &products));
    let fit = {
        let (mut sx, mut sy, mut sxx, mut sxy) = (0i64, 0i64, 0i64, 0i64);
        for p in &products {
            sx += p.weight;
            sy += p.price;
            sxx += p.weight * p.weight;
            sxy += p.weight * p.price;
        }
        let (n, sx, sy, sxx, sxy) = (products.len() as f64, sx as f64, sy as f64, sxx as f64, sxy as f64);
        let slope = (n * sxy - sx * sy) / (n * sxx - sx * sx);
        let intercept = (sy - slope * sx) / n;
        ((slope * 1e6) as i64, (intercept * 1e6) as i64)
    };
    {
        let d = &mut digests[6];
        for (r, cats) in stats.iter().enumerate() {
            for (c, s) in cats.iter().enumerate() {
                if let Some(s) = s {
                    for x in [r as i64, c as i64, s.n, s.sum, s.mean_micro, s.variance, s.std_milli, s.median] {
                        d.int(x);
                    }
                }
            }
        }
        d.int(fit.0);
        d.int(fit.1);
    }

    lap("stats");
    // stage 7: text
    let mut city_counts = [0i64; CITIES.len()];
    let mut plus4 = 0i64;
    for o in &orders {
        if let Some(c) = CITIES.iter().position(|&c| c == o.city) {
            city_counts[c] += 1;
        }
        if o.postal.len() == 10 {
            plus4 += 1;
        }
    }
    let mut invoice_hashes: Vec<u64> = Vec::new();
    let mut invoice_bytes = 0i64;
    let mut text = String::new();
    for o in orders.iter().filter(|o| o.billable()) {
        invoice(o, &products, &mut text);
        invoice_bytes += text.len() as i64;
        invoice_hashes.push(fnv(text.as_bytes()));
    }
    {
        let d = &mut digests[7];
        for &c in &city_counts {
            d.int(c);
        }
        d.int(plus4);
        d.int(invoice_hashes.len() as i64);
        d.int(invoice_bytes);
    }

    lap("text");
    // stage 8: rules
    let rules = parse_rules(&input.rules);
    // the rules that apply to each (region, payment), in id order
    let mut scoped: Vec<Vec<usize>> = vec![Vec::new(); REGIONS.len() * PAYMENTS.len()];
    for (k, r) in rules.iter().enumerate() {
        scoped[r.region * PAYMENTS.len() + r.payment].push(k);
    }
    let mut hits = vec![0i64; rules.len()];
    let (mut discount_total, mut fraud_flags, mut fraud_score_total) = (0i64, 0i64, 0i64);
    for o in &orders {
        let (mut discount, mut score) = (0i64, 0i64);
        for &k in &scoped[o.region * PAYMENTS.len() + o.payment] {
            let rule = &rules[k];
            if eval(&rule.cond, o).bool() {
                hits[k] += 1;
                if rule.fraud {
                    score += rule.amount;
                } else {
                    discount += o.subtotal * rule.amount / 10_000;
                }
            }
        }
        discount_total += discount.min(o.subtotal / 2);
        fraud_score_total += score;
        if score >= 100 {
            fraud_flags += 1;
        }
    }
    {
        let d = &mut digests[8];
        d.int(rules.len() as i64);
        for (r, &h) in rules.iter().zip(&hits) {
            d.int(r.id);
            d.int(h);
        }
        d.int(discount_total);
        d.int(fraud_flags);
        d.int(fraud_score_total);
    }

    lap("rules");
    // stage 9: output
    let unique: HashSet<u64> = invoice_hashes.iter().copied().collect();
    let hash_sum = invoice_hashes.iter().fold(0u64, |a, &h| a.wrapping_add(h));
    let billable = groups.iter().map(|g| g.billable).sum::<i64>();
    let mut report = String::new();
    write!(report, "{{\"orders\":{},\"valid\":{},\"billable\":{},\"rejected\":{{", n, orders.len(), billable).unwrap();
    for (k, name) in REJECTS.iter().enumerate() {
        write!(report, "{}\"{}\":{}", if k > 0 { "," } else { "" }, name, rejects[k]).unwrap();
    }
    report.push_str("},\"revenue\":{");
    for (r, name) in REGIONS.iter().enumerate() {
        write!(report, "{}\"{}\":{}", if r > 0 { "," } else { "" }, name, groups[r].revenue).unwrap();
    }
    report.push_str("},\"top_customers\":[");
    for (k, &(c, v)) in top_customers.iter().take(10).enumerate() {
        write!(report, "{}[{},{}]", if k > 0 { "," } else { "" }, c, v).unwrap();
    }
    report.push_str("],\"top_products\":[");
    for (k, &p) in top_products.iter().take(10).enumerate() {
        write!(report, "{}[\"{}\",{}]", if k > 0 { "," } else { "" }, products[p].sku, units[p]).unwrap();
    }
    report.push_str("],\"topo_first\":[");
    for (k, &v) in topo.iter().take(10).enumerate() {
        write!(report, "{}{}", if k > 0 { "," } else { "" }, v).unwrap();
    }
    write!(
        report,
        "],\"delivery_total\":{},\"fit\":{{\"slope_micro\":{},\"intercept_micro\":{}}},\"discount_total\":{},\"fraud_flags\":{},\"invoices\":{},\"unique_invoices\":{},\"duplicate_invoices\":{}}}",
        ship_by_region.iter().sum::<i64>(),
        fit.0,
        fit.1,
        discount_total,
        fraud_flags,
        invoice_hashes.len(),
        unique.len(),
        invoice_hashes.len() - unique.len()
    )
    .unwrap();
    {
        let d = &mut digests[9];
        d.text(&report);
        d.hex(hash_sum);
        d.int(unique.len() as i64);
    }

    lap("output");
    let mut all = String::new();
    for (k, d) in digests.iter().enumerate() {
        writeln!(all, "stage {} {} {:016x}", k, STAGE_NAMES[k], d.h).unwrap();
    }
    if show_stages {
        print!("{}", all);
    }
    if show_report {
        println!("{}", report);
    }
    println!("pipeline N={} checksum={:016x}", n, fnv(all.as_bytes()));
}
