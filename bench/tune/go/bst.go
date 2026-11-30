// Twin of bench/interleave/bst.vu (Go, standard library): the same keys, the same tree (each
// subtree's root a random one of its keys, children made before their parent), the same lookups, the
// search written the same way (recursive).
package main

import (
	"fmt"
	"os"
	"sort"
	"strconv"
	"time"
)

type Node struct {
	key         int64
	left, right *Node
}

func lcg(x int64) int64 { return int64(uint64(x)*6364136223846793005 + 1442695040888963407) }

func has(t *Node, key int64) bool {
	if t == nil {
		return false
	}
	if key < t.key {
		return has(t.left, key)
	} else if key > t.key {
		return has(t.right, key)
	}
	return true
}

func keyOr(t *Node, key int64) int64 {
	if t == nil {
		return -1
	}
	if key < t.key {
		return keyOr(t.left, key)
	} else if key > t.key {
		return keyOr(t.right, key)
	}
	return t.key
}

func build(ks []int64, lo, hi int, seed *int64) *Node {
	if lo >= hi {
		return nil
	}
	*seed = lcg(*seed)
	m := lo + int((uint64(*seed)>>33)%uint64(hi-lo))
	l := build(ks, lo, m, seed)
	r := build(ks, m+1, hi, seed)
	return &Node{ks[m], l, r}
}

func main() {
	env := func(k string, d int) int {
		if v, err := strconv.Atoi(os.Getenv(k)); err == nil {
			return v
		}
		return d
	}
	n, q := env("N", 10000000), env("Q", 2000000)
	x := int64(12345)
	raw := make([]int64, 0, n)
	for i := 0; i < n; i++ {
		x = lcg(x)
		raw = append(raw, int64(uint64(x)>>24))
	}
	sort.Slice(raw, func(i, j int) bool { return raw[i] < raw[j] })
	ks := []int64{}
	for i := range raw {
		if i == 0 || raw[i] != raw[i-1] {
			ks = append(ks, raw[i])
		}
	}
	seed := int64(777)
	root := build(ks, 0, len(ks), &seed)
	qs := make([]int64, 0, q)
	y := int64(999)
	for i := 0; i < q; i++ {
		y = lcg(y)
		if i%2 == 0 {
			qs = append(qs, ks[(uint64(y)>>33)%uint64(len(ks))])
		} else {
			qs = append(qs, int64(uint64(y)>>24))
		}
	}
	t0 := time.Now()
	hits := 0
	for _, k := range qs {
		if has(root, k) {
			hits++
		}
	}
	t1 := time.Now()
	found := []int64{}
	misses := 0
	for _, k := range qs {
		found = append(found, keyOr(root, k))
		if found[len(found)-1] < 0 {
			misses++
		}
	}
	t2 := time.Now()
	var fh int64
	for _, v := range found {
		fh = (fh*31 + v + 7) % 1000000007
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s (count %.3f, push %.3f)\n", t2.Sub(t0).Seconds(), t1.Sub(t0).Seconds(), t2.Sub(t1).Seconds())
	fmt.Printf("hits %d of %d, %d keys; %d misses, %d\n", hits, q, len(ks), misses, fh)
}
