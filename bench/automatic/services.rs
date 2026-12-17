// Same work and inputs as services.vu, including stable ties.
fn header(line: &str, wanted: &str) -> bool {
    line.split_once(':')
        .is_some_and(|(name, _)| !name.is_empty() && name.to_lowercase() == wanted)
}

fn log_entry(line: &str) -> usize {
    let mut fields = line.split('|');
    let method = fields.next().unwrap();
    fields.nth(1).map_or(0, |s| method.len() + 3 * s.len())
}

fn token(s: &str) -> usize {
    match s {
        "while" | "for" | "break" | "continue" | "loop" | "return" => 1,
        "if" | "else" | "switch" | "case" | "default" | "match" => 2,
        "class" | "struct" | "enum" | "type" | "interface" | "fn" => 3,
        "let" | "var" | "static" | "const" | "global" | "export" => 4,
        "try" | "throw" | "catch" | "finally" | "panic" | "fail" => 5,
        "import" | "from" | "module" | "package" | "include" | "use" => 6,
        _ => 0,
    }
}

fn project_key(name: &str) -> String {
    name.to_lowercase().replace('-', "_")
}

fn requests(test: usize, n: usize, project: &str) -> usize {
    let headers = [
        "Content-Type: text/html",
        "X-Request-ID: f2",
        "Accept: */*",
        "content-TYPE: application/json",
        "Connection: close",
        "Host: local",
        "malformed",
        "CONTENT-TYPE: text/plain",
    ];
    let records = [
        "GET|/|200|129B|10ms|127.0.0.1|edge|ok|gzip|A12|req|v1|no-cache|html",
        "POST|/api|201|0B|3ms|10.0.0.1|local|ok|raw|B32|req|v2|cached|json",
        "HEAD||304|0B|0s|10.0.0.2|edge|hit|raw|C9|req|v1|hit|html",
        "bad",
    ];
    let words = [
        "else",
        "while",
        "id",
        "catch",
        "run",
        "match",
        "let",
        "case",
        "module",
        "struct",
        "private",
        "entry",
        "package",
        "static",
        "finally",
        "interface",
    ];
    let keys = [
        "build_log",
        "web_controller",
        "main_screen",
        "mosaic_view",
        "user_id",
        "mosaic_view",
        "items",
        "server",
    ];
    match test {
        1 => (0..n)
            .filter(|&i| header(headers[i % headers.len()], "content-type"))
            .map(|i| i % 31)
            .sum(),
        2 => (0..n).map(|i| log_entry(records[i % records.len()])).sum(),
        3 => (0..n).map(|i| token(words[i % words.len()])).sum(),
        4 => (0..n)
            .filter(|&i| keys[i % keys.len()] == project_key(project))
            .map(|i| i % 31)
            .sum(),
        _ => 0,
    }
}

fn scratch(n: usize) -> usize {
    let mut total = 0;
    for pass in 0..n {
        let size = 64 + (total + pass) % 193;
        let mut scores = vec![0.5; size];
        for j in 1..size {
            scores[j] += scores[j - 1] + ((j + pass) % 7) as f64;
        }
        total += scores[size - 1] as usize;
    }
    total
}

fn page(offset: usize, seed: usize) -> usize {
    let mut hits: Vec<_> = (0..50_000)
        .map(|i| ((i * 3727 + seed) % 10429, i))
        .collect();
    hits.sort_by_key(|h| h.0);
    let mut sum = hits.len();
    for j in offset..(offset + 50).min(hits.len()) {
        sum += (j + 1) * hits[j].1;
    }
    sum
}

fn show_hidden(query: &str) -> bool {
    query.starts_with('.')
}

fn search_paths(query: &str, n: usize) -> usize {
    let paths = [
        "src/mosaic-view/window.vu",
        "test/index.vu",
        ".cache/mosaic-view",
        "server/routes.vu",
        "mosaic-view/preview.png",
        "mosaic/model.vu",
        "mosaic-view.vu",
        "docs/setup.md",
    ];
    let mut total = 0;
    for i in 0..n {
        let path = paths[i % paths.len()];
        if !show_hidden(query) && path.starts_with('.') {
            continue;
        }
        if path.contains(&query.to_lowercase()) {
            total += i % 31;
        }
    }
    total
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let test: usize = args[1].parse().unwrap();
    let n: usize = args[2].parse().unwrap();
    let total = match test {
        5 => scratch(n),
        6 => (0..n).map(|j| page(j % 10 * 50, j * 7)).sum(),
        7 => search_paths(&args[3], n),
        _ => requests(test, n, &args[3]),
    };
    println!("{total}");
}
