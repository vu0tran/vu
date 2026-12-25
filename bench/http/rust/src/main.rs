// The HTTP benchmark server in Rust (see ../server.vu for the endpoints).
//   ./server PORT http [THREADS]   axum (hyper) on tokio
//   ./server PORT raw [THREADS]    the same minimal HTTP handling as server.vu, over plain TCP (tokio)
// The JSON work is serde_json in both. One thread runs tokio's current-thread runtime, more run
// its multi-thread one with that many workers.
use axum::{
    body::Bytes,
    http::{header::CONTENT_TYPE, StatusCode},
    response::IntoResponse,
    routing::{get, post},
    Router,
};
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

#[derive(Deserialize)]
struct Item {
    #[serde(default)]
    sku: String,
    #[serde(default)]
    qty: i64,
    #[serde(default)]
    price_cents: i64,
    #[serde(default)]
    gift: bool,
}

#[derive(Deserialize, Default)]
struct Customer {
    #[serde(default)]
    name: String,
}

#[derive(Deserialize)]
struct Order {
    #[serde(default)]
    id: String,
    #[serde(default)]
    customer: Customer,
    #[serde(default)]
    coupon: String,
    #[serde(default)]
    items: Vec<Item>,
}

#[derive(Serialize)]
struct Reply {
    id: String,
    customer: String,
    items: usize,
    quantity: i64,
    subtotal: i64,
    discount: i64,
    total: i64,
    gifts: i64,
    bulk: Vec<String>,
}

#[derive(Serialize)]
struct ErrorReply {
    error: String,
}

// Parses an order and returns the JSON reply, or the error as JSON.
fn handle_order(body: &[u8]) -> Result<Vec<u8>, Vec<u8>> {
    let o: Order = match serde_json::from_slice(body) {
        Ok(o) => o,
        Err(e) => return Err(serde_json::to_vec(&ErrorReply { error: e.to_string() }).unwrap()),
    };
    let mut r = Reply {
        id: o.id,
        customer: o.customer.name,
        items: o.items.len(),
        quantity: 0,
        subtotal: 0,
        discount: 0,
        total: 0,
        gifts: 0,
        bulk: Vec::new(),
    };
    for it in o.items {
        r.quantity += it.qty;
        r.subtotal += it.qty * it.price_cents;
        if it.gift {
            r.gifts += 1;
        }
        if it.qty >= 5 {
            r.bulk.push(it.sku);
        }
    }
    if o.coupon == "SAVE10" {
        r.discount = r.subtotal / 10;
    }
    r.total = r.subtotal - r.discount;
    Ok(serde_json::to_vec(&r).unwrap())
}

// ---- http: axum

async fn hello() -> impl IntoResponse {
    ([(CONTENT_TYPE, "text/plain")], "Hello, World!")
}

async fn order(body: Bytes) -> impl IntoResponse {
    match handle_order(&body) {
        Ok(out) => (StatusCode::OK, [(CONTENT_TYPE, "application/json")], out),
        Err(out) => (StatusCode::BAD_REQUEST, [(CONTENT_TYPE, "application/json")], out),
    }
}

async fn serve_http(listener: TcpListener) {
    let app = Router::new().route("/", get(hello)).route("/order", post(order));
    axum::serve(listener, app).await.unwrap();
}

// ---- raw: the same framing as server.vu

fn respond(out: &mut Vec<u8>, status: &str, kind: &str, body: &[u8]) {
    out.extend_from_slice(b"HTTP/1.1 ");
    out.extend_from_slice(status.as_bytes());
    out.extend_from_slice(b"\r\nContent-Type: ");
    out.extend_from_slice(kind.as_bytes());
    out.extend_from_slice(b"\r\nContent-Length: ");
    out.extend_from_slice(body.len().to_string().as_bytes());
    out.extend_from_slice(b"\r\n\r\n");
    out.extend_from_slice(body);
}

fn find(hay: &[u8], needle: &[u8]) -> Option<usize> {
    hay.windows(needle.len()).position(|w| w == needle)
}

// Content-Length of the head: 0 if none, -1 if malformed.
fn content_length(head: &[u8]) -> i64 {
    let key = b"\r\ncontent-length:";
    let at = head
        .windows(key.len())
        .position(|w| w.eq_ignore_ascii_case(key));
    let Some(i) = at else { return 0 };
    let rest = &head[i + key.len()..];
    let end = rest.iter().position(|&b| b == b'\r').unwrap_or(rest.len());
    match std::str::from_utf8(&rest[..end]).ok().and_then(|s| s.trim().parse::<i64>().ok()) {
        Some(n) if n >= 0 => n,
        _ => -1,
    }
}

fn handle(head: &[u8], body: &[u8], out: &mut Vec<u8>) {
    if head.starts_with(b"GET / ") {
        respond(out, "200 OK", "text/plain", b"Hello, World!");
    } else if head.starts_with(b"POST /order ") {
        match handle_order(body) {
            Ok(r) => respond(out, "200 OK", "application/json", &r),
            Err(e) => respond(out, "400 Bad Request", "application/json", &e),
        }
    } else {
        respond(out, "404 Not Found", "text/plain", b"not found");
    }
}

async fn serve_conn(mut c: TcpStream) {
    let _ = c.set_nodelay(true);
    let mut buf: Vec<u8> = Vec::with_capacity(65536);
    let mut tmp = vec![0u8; 65536];
    let mut out: Vec<u8> = Vec::new();
    loop {
        let n = match c.read(&mut tmp).await {
            Ok(0) | Err(_) => return,
            Ok(n) => n,
        };
        buf.extend_from_slice(&tmp[..n]);
        out.clear();
        let mut at = 0;
        let mut broken = false;
        while let Some(i) = find(&buf[at..], b"\r\n\r\n") {
            let end = at + i + 4;
            let cl = content_length(&buf[at..end]);
            if cl < 0 || cl > 1 << 20 {
                respond(&mut out, "400 Bad Request", "text/plain", b"bad Content-Length");
                broken = true;
                break;
            }
            let cl = cl as usize;
            if end + cl > buf.len() {
                break;
            }
            handle(&buf[at..end], &buf[end..end + cl], &mut out);
            at = end + cl;
        }
        buf.drain(..at);
        if !out.is_empty() && c.write_all(&out).await.is_err() {
            return;
        }
        if broken {
            return;
        }
    }
}

async fn serve_raw(listener: TcpListener) {
    loop {
        if let Ok((c, _)) = listener.accept().await {
            tokio::spawn(serve_conn(c));
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let port = args.get(1).map(String::as_str).unwrap_or("8080");
    let mode = args.get(2).map(String::as_str).unwrap_or("http");
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(1);
    let rt = if threads <= 1 {
        tokio::runtime::Builder::new_current_thread().enable_io().build().unwrap()
    } else {
        tokio::runtime::Builder::new_multi_thread()
            .worker_threads(threads)
            .enable_io()
            .build()
            .unwrap()
    };
    rt.block_on(async {
        let listener = TcpListener::bind(format!("0.0.0.0:{port}")).await.unwrap();
        if mode == "http" {
            serve_http(listener).await;
        } else {
            serve_raw(listener).await;
        }
    });
}
