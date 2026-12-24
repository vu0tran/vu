use std::collections::HashMap;
fn main() {
    let text = std::io::read_to_string(std::io::stdin()).unwrap();
    let mut dirs = HashMap::new();
    for line in text.lines() {
        let (path, size) = line.split_once(' ').unwrap();
        let size: i64 = size.parse().unwrap();
        for (i, _) in path.match_indices('/') {
            let key = &path[..i.max(1)];
            let e = dirs.entry(key).or_insert((0, 0));
            e.0 += size;
            e.1 += 1;
        }
    }
    let mut top: Vec<_> = dirs.into_iter().collect();
    top.sort_by_key(|&(dir, (size, _))| (-size, dir));
    for (dir, (size, files)) in top.into_iter().take(25) {
        println!("{dir} {size} {files}");
    }
}
