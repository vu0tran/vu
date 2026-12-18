//! HTTP/1 reference for bench/http/run.sh. The client verifies each
//! server against the same independent reference response in check.py.
use http_body_util::{BodyExt, Full, Limited};
use hyper::body::{Bytes, Incoming};
use hyper::{server::conn::http1, service::service_fn, Method, Request, Response};
use hyper_util::rt::TokioIo;
use serde::{Deserialize, Serialize};
use std::{borrow::Cow, convert::Infallible, io};
use tokio::{net::TcpListener, runtime::Builder};

#[derive(Deserialize)]
struct Customer<'a> {
    #[serde(borrow)]
    name: Cow<'a, str>,
}

#[derive(Deserialize)]
struct Item<'a> {
    #[serde(borrow)]
    sku: Cow<'a, str>,
    qty: i64,
    price_cents: i64,
    gift: Option<bool>,
}

#[derive(Deserialize)]
struct Order<'a> {
    #[serde(borrow)]
    id: Cow<'a, str>,
    #[serde(borrow)]
    customer: Customer<'a>,
    #[serde(borrow)]
    coupon: Option<Cow<'a, str>>,
    #[serde(borrow)]
    items: Vec<Item<'a>>,
}

#[derive(Serialize)]
struct Summary<'a> {
    id: &'a str,
    customer: &'a str,
    items: usize,
    quantity: i64,
    subtotal: i64,
    discount: i64,
    total: i64,
    gifts: i64,
    bulk: Vec<&'a str>,
}

fn order(input: &[u8]) -> Option<Vec<u8>> {
    let o: Order = serde_json::from_slice(input).ok()?;
    let mut quantity = 0_i64;
    let mut subtotal = 0_i64;
    let mut gifts = 0;
    let mut bulk = Vec::new();
    for item in &o.items {
        quantity = quantity.checked_add(item.qty)?;
        subtotal = subtotal.checked_add(item.qty.checked_mul(item.price_cents)?)?;
        if item.gift == Some(true) {
            gifts += 1;
        }
        if item.qty >= 5 {
            bulk.push(item.sku.as_ref());
        }
    }
    let discount = if o.coupon.as_deref() == Some("SAVE10") {
        subtotal / 10
    } else {
        0
    };
    serde_json::to_vec(&Summary {
        id: &o.id,
        customer: &o.customer.name,
        items: o.items.len(),
        quantity,
        subtotal,
        discount,
        total: subtotal - discount,
        gifts,
        bulk,
    })
    .ok()
}

fn reply(status: u16, content_type: &'static str, body: impl Into<Bytes>) -> Response<Full<Bytes>> {
    Response::builder()
        .status(status)
        .header("content-type", content_type)
        .body(Full::new(body.into()))
        .unwrap()
}

async fn route(req: Request<Incoming>) -> Result<Response<Full<Bytes>>, Infallible> {
    let res = match (req.method(), req.uri().path()) {
        (&Method::GET, "/") => reply(200, "text/plain", "Hello, World!"),
        (&Method::POST, "/order") => {
            let body = Limited::new(req.into_body(), 10 * 1024 * 1024)
                .collect()
                .await;
            match body.ok().and_then(|b| order(&b.to_bytes())) {
                Some(data) => reply(200, "application/json", data),
                None => reply(400, "application/json", r#"{"error":"invalid order"}"#),
            }
        }
        _ => reply(404, "text/plain", "not found"),
    };
    Ok(res)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_order_and_rejects_malformed_json() {
        let response = order(include_bytes!("../order.json")).unwrap();
        assert_eq!(response, include_bytes!("../expected.json"));
        assert!(order(br#"{"id":"x","items":[1"#).is_none());
    }

    #[test]
    fn accepts_escaped_names_and_missing_optional_values() {
        let response =
            order(br#"{"id":"1","customer":{"name":"A\u0020B"},"items":[{"sku":"X","qty":5,"price_cents":9}]}"#).unwrap();
        assert_eq!(response, br#"{"id":"1","customer":"A B","items":1,"quantity":5,"subtotal":45,"discount":0,"total":45,"gifts":0,"bulk":["X"]}"#);
    }
}

async fn serve(port: u16) -> io::Result<()> {
    let listener = TcpListener::bind(("127.0.0.1", port)).await?;
    loop {
        let (stream, _) = listener.accept().await?;
        stream.set_nodelay(true)?;
        tokio::spawn(async move {
            let _ = http1::Builder::new()
                .auto_date_header(false)
                .serve_connection(TokioIo::new(stream), service_fn(route))
                .await;
        });
    }
}

fn main() -> io::Result<()> {
    let mut args = std::env::args().skip(1);
    let port = args.next().unwrap().parse().unwrap();
    let workers: usize = args.next().map_or(1, |n| n.parse().unwrap());
    let mut runtime = if workers == 1 {
        Builder::new_current_thread()
    } else {
        let mut b = Builder::new_multi_thread();
        b.worker_threads(workers);
        b
    };
    runtime.enable_all().build()?.block_on(serve(port))
}
