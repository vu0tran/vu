// json: write N records as JSON, read them back, three rounds. Rust's std has no JSON, so this is
// a hand-written serializer and parser for these types (what serde would generate, roughly):
// compact output as JSON.stringify writes it, a parser that takes fields in any order, skips
// unknown ones, decodes escapes (\u with surrogate pairs) and checks types.
use std::fmt::Write as FmtWrite;
use std::io::Write;

struct Item {
    id: i64,
    name: String,
    price: f64,
    tags: Vec<String>,
    active: bool,
    scores: Vec<i64>,
}

struct Doc {
    title: String,
    items: Vec<Item>,
}

fn make(n: i64, round: i64) -> Doc {
    let mut items = Vec::new();
    for i in 0..n {
        let name = if i % 50 == 0 { format!("it\"em\" {}\nnext\tcafé", i) } else { format!("item {}", i) };
        let tags: Vec<String> = (0..i % 4).map(|t| format!("tag{}", t)).collect();
        let scores: Vec<i64> = (0..i % 6).map(|s| i * s - 1000 + round).collect();
        items.push(Item { id: i, name, price: (i % 10000) as f64 / 100.0 + 0.25, tags, active: i % 3 == 0, scores });
    }
    Doc { title: format!("round {}", round), items }
}

fn w_str(out: &mut String, s: &str) {
    out.push('"');
    let b = s.as_bytes();
    let mut start = 0;
    for (i, &c) in b.iter().enumerate() {
        let esc: Option<&str> = match c {
            b'"' => Some("\\\""),
            b'\\' => Some("\\\\"),
            b'\n' => Some("\\n"),
            b'\r' => Some("\\r"),
            b'\t' => Some("\\t"),
            8 => Some("\\b"),
            12 => Some("\\f"),
            0..=31 => None,
            _ => continue,
        };
        out.push_str(&s[start..i]);
        match esc {
            Some(e) => out.push_str(e),
            None => write!(out, "\\u{:04x}", c).unwrap(),
        }
        start = i + 1;
    }
    out.push_str(&s[start..]);
    out.push('"');
}

fn w_f64(out: &mut String, x: f64) {
    if x.is_finite() { write!(out, "{}", x).unwrap() } else { out.push_str("null") }
}

fn w_doc(out: &mut String, d: &Doc) {
    out.push_str("{\"title\":");
    w_str(out, &d.title);
    out.push_str(",\"items\":[");
    for (k, it) in d.items.iter().enumerate() {
        if k > 0 {
            out.push(',');
        }
        write!(out, "{{\"id\":{},\"name\":", it.id).unwrap();
        w_str(out, &it.name);
        out.push_str(",\"price\":");
        w_f64(out, it.price);
        out.push_str(",\"tags\":[");
        for (j, t) in it.tags.iter().enumerate() {
            if j > 0 {
                out.push(',');
            }
            w_str(out, t);
        }
        out.push_str("],\"active\":");
        out.push_str(if it.active { "true" } else { "false" });
        out.push_str(",\"scores\":[");
        for (j, s) in it.scores.iter().enumerate() {
            if j > 0 {
                out.push(',');
            }
            write!(out, "{}", s).unwrap();
        }
        out.push_str("]}");
    }
    out.push_str("]}");
}

struct P<'a> {
    s: &'a [u8],
    i: usize,
}

type R<T> = Result<T, String>;

impl<'a> P<'a> {
    fn ws(&mut self) {
        while self.i < self.s.len() && matches!(self.s[self.i], b' ' | b'\n' | b'\t' | b'\r') {
            self.i += 1;
        }
    }
    fn peek(&mut self) -> u8 {
        self.ws();
        if self.i < self.s.len() { self.s[self.i] } else { 0 }
    }
    fn eat(&mut self, c: u8) -> R<()> {
        if self.peek() != c {
            return Err(format!("expected '{}' at byte {}", c as char, self.i));
        }
        self.i += 1;
        Ok(())
    }
    fn hex4(&mut self) -> R<u32> {
        if self.i + 4 > self.s.len() {
            return Err("bad escape".into());
        }
        let h = std::str::from_utf8(&self.s[self.i..self.i + 4]).map_err(|_| "bad escape")?;
        let v = u32::from_str_radix(h, 16).map_err(|_| "bad escape")?;
        self.i += 4;
        Ok(v)
    }
    fn string(&mut self) -> R<String> {
        self.eat(b'"')?;
        let mut out: Vec<u8> = Vec::new();
        loop {
            let start = self.i;
            while self.i < self.s.len() && self.s[self.i] != b'"' && self.s[self.i] != b'\\' && self.s[self.i] >= 0x20 {
                self.i += 1;
            }
            out.extend_from_slice(&self.s[start..self.i]);
            if self.i >= self.s.len() {
                return Err("unterminated string".into());
            }
            let c = self.s[self.i];
            self.i += 1;
            if c == b'"' {
                break;
            }
            if c != b'\\' {
                return Err(format!("control character in string at byte {}", self.i - 1));
            }
            if self.i >= self.s.len() {
                return Err("unterminated string".into());
            }
            let e = self.s[self.i];
            self.i += 1;
            match e {
                b'"' => out.push(b'"'),
                b'\\' => out.push(b'\\'),
                b'/' => out.push(b'/'),
                b'b' => out.push(8),
                b'f' => out.push(12),
                b'n' => out.push(b'\n'),
                b'r' => out.push(b'\r'),
                b't' => out.push(b'\t'),
                b'u' => {
                    let mut cp = self.hex4()?;
                    if (0xD800..0xDC00).contains(&cp) && self.s[self.i..].starts_with(b"\\u") {
                        self.i += 2;
                        let lo = self.hex4()?;
                        if !(0xDC00..0xE000).contains(&lo) {
                            return Err("bad surrogate".into());
                        }
                        cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                    }
                    let ch = char::from_u32(cp).ok_or("bad code point")?;
                    let mut b = [0u8; 4];
                    out.extend_from_slice(ch.encode_utf8(&mut b).as_bytes());
                }
                _ => return Err("bad escape".into()),
            }
        }
        String::from_utf8(out).map_err(|_| "string isn't UTF-8".into())
    }
    fn number(&mut self) -> &'a str {
        self.ws();
        let start = self.i;
        while self.i < self.s.len() && matches!(self.s[self.i], b'-' | b'+' | b'.' | b'e' | b'E' | b'0'..=b'9') {
            self.i += 1;
        }
        std::str::from_utf8(&self.s[start..self.i]).unwrap()
    }
    fn int(&mut self) -> R<i64> {
        let at = self.i;
        self.number().parse().map_err(|_| format!("expected an integer at byte {}", at))
    }
    fn float(&mut self) -> R<f64> {
        let at = self.i;
        self.number().parse().map_err(|_| format!("expected a number at byte {}", at))
    }
    fn boolean(&mut self) -> R<bool> {
        self.ws();
        if self.s[self.i..].starts_with(b"true") {
            self.i += 4;
            Ok(true)
        } else if self.s[self.i..].starts_with(b"false") {
            self.i += 5;
            Ok(false)
        } else {
            Err(format!("expected true or false at byte {}", self.i))
        }
    }
    // a value of any type, skipped
    fn skip(&mut self) -> R<()> {
        match self.peek() {
            b'"' => {
                self.string()?;
            }
            b'{' => {
                self.object(|p, _| p.skip())?;
            }
            b'[' => {
                self.array(|p| p.skip())?;
            }
            b't' | b'f' => {
                self.boolean()?;
            }
            b'n' => {
                if !self.s[self.i..].starts_with(b"null") {
                    return Err("bad literal".into());
                }
                self.i += 4;
            }
            _ => {
                self.float()?;
            }
        }
        Ok(())
    }
    fn array(&mut self, mut each: impl FnMut(&mut Self) -> R<()>) -> R<()> {
        self.eat(b'[')?;
        if self.peek() == b']' {
            self.i += 1;
            return Ok(());
        }
        loop {
            each(self)?;
            match self.peek() {
                b',' => self.i += 1,
                b']' => {
                    self.i += 1;
                    return Ok(());
                }
                _ => return Err(format!("expected ',' or ']' at byte {}", self.i)),
            }
        }
    }
    fn object(&mut self, mut each: impl FnMut(&mut Self, &str) -> R<()>) -> R<()> {
        self.eat(b'{')?;
        if self.peek() == b'}' {
            self.i += 1;
            return Ok(());
        }
        loop {
            let k = self.string()?;
            self.eat(b':')?;
            each(self, &k)?;
            match self.peek() {
                b',' => self.i += 1,
                b'}' => {
                    self.i += 1;
                    return Ok(());
                }
                _ => return Err(format!("expected ',' or '}}' at byte {}", self.i)),
            }
        }
    }
    fn item(&mut self) -> R<Item> {
        let (mut id, mut name, mut price, mut tags, mut active, mut scores) = (None, None, None, None, None, None);
        self.object(|p, k| {
            match k {
                "id" => id = Some(p.int()?),
                "name" => name = Some(p.string()?),
                "price" => price = Some(p.float()?),
                "tags" => {
                    let mut v = Vec::new();
                    p.array(|p| {
                        v.push(p.string()?);
                        Ok(())
                    })?;
                    tags = Some(v)
                }
                "active" => active = Some(p.boolean()?),
                "scores" => {
                    let mut v = Vec::new();
                    p.array(|p| {
                        v.push(p.int()?);
                        Ok(())
                    })?;
                    scores = Some(v)
                }
                _ => p.skip()?,
            }
            Ok(())
        })?;
        Ok(Item {
            id: id.ok_or("missing id")?,
            name: name.ok_or("missing name")?,
            price: price.ok_or("missing price")?,
            tags: tags.ok_or("missing tags")?,
            active: active.ok_or("missing active")?,
            scores: scores.ok_or("missing scores")?,
        })
    }
    fn doc(&mut self) -> R<Doc> {
        let (mut title, mut items) = (None, None);
        self.object(|p, k| {
            match k {
                "title" => title = Some(p.string()?),
                "items" => {
                    let mut v = Vec::new();
                    p.array(|p| {
                        v.push(p.item()?);
                        Ok(())
                    })?;
                    items = Some(v)
                }
                _ => p.skip()?,
            }
            Ok(())
        })?;
        Ok(Doc { title: title.ok_or("missing title")?, items: items.ok_or("missing items")? })
    }
}

fn main() {
    let n: i64 = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(100000);
    let out = std::io::stdout();
    let mut out = std::io::BufWriter::new(out.lock());
    let mut check: i64 = 0;
    for round in 0..3 {
        let doc = make(n, round);
        let mut text = String::new();
        w_doc(&mut text, &doc);
        let back = P { s: text.as_bytes(), i: 0 }.doc().unwrap();
        let mut price = 0.0;
        let mut sc = 0i64;
        let mut tags = 0i64;
        for it in &back.items {
            price += it.price;
            for s in &it.scores {
                sc += s;
            }
            tags += it.tags.len() as i64;
            if it.active {
                check += 1;
            }
        }
        let mut again = String::new();
        w_doc(&mut again, &back);
        if again != text {
            writeln!(out, "round trip differs").unwrap();
        }
        check = check.wrapping_mul(31).wrapping_add(text.len() as i64).wrapping_add(sc).wrapping_add(tags);
        writeln!(out, "{}: {} bytes, price {:.2}, scores {}, tags {}", back.title, text.len(), price, sc, tags).unwrap();
        if round == 0 {
            writeln!(out, "{}", &text[0..300]).unwrap();
        }
    }
    writeln!(out, "check {}", check).unwrap();
}
