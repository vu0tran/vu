// (bench/interleave/bst_go.go: the twin of tree_search.vu and tree_search.rs)
// Twin of bst.vu (and of bst_tree_rs.rs): the same keys, the same tree (pointer nodes, each subtree's
// root a random one of its keys, children made before their parent), the same lookups. The searches
// are loops down the tree, as Go is usually written (gc doesn't turn the recursive form into one).
package main

import (
	"fmt"
	"os"
	"slices"
	"strconv"
	"time"
)

type Node struct {
	key         int
	left, right *Node
}

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }

func has(t *Node, key int) bool {
	for t != nil {
		if key < t.key {
			t = t.left
		} else if key > t.key {
			t = t.right
		} else {
			return true
		}
	}
	return false
}

func keyOr(t *Node, key int) int {
	for t != nil {
		if key < t.key {
			t = t.left
		} else if key > t.key {
			t = t.right
		} else {
			return t.key
		}
	}
	return -1
}

func build(ks []int, lo, hi int, seed *int) *Node {
	if lo >= hi {
		return nil
	}
	*seed = lcg(*seed)
	m := lo + int(uint64(*seed)>>33)%(hi-lo)
	l := build(ks, lo, m, seed)
	r := build(ks, m+1, hi, seed)
	return &Node{ks[m], l, r}
}

func env(name string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(name)); err == nil {
		return v
	}
	return d
}

func main() {
	n, q := env("N", 10000000), env("Q", 2000000)
	x := 12345
	raw := make([]int, 0, n)
	for i := 0; i < n; i++ {
		x = lcg(x)
		raw = append(raw, int(uint64(x)>>24))
	}
	slices.Sort(raw)
	ks := slices.Compact(raw)
	seed := 777
	root := build(ks, 0, len(ks), &seed)
	qs := make([]int, 0, q)
	y := 999
	for i := 0; i < q; i++ {
		y = lcg(y)
		if i%2 == 0 {
			qs = append(qs, ks[int(uint64(y)>>33)%len(ks)])
		} else {
			qs = append(qs, int(uint64(y)>>24))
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
	var found []int
	misses := 0
	for _, k := range qs {
		found = append(found, keyOr(root, k))
		if found[len(found)-1] < 0 {
			misses++
		}
	}
	t2 := time.Now()
	fh := 0
	for _, v := range found {
		fh = (fh*31 + v + 7) % 1000000007
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s (count %.3f, push %.3f)\n", t2.Sub(t0).Seconds(), t1.Sub(t0).Seconds(), t2.Sub(t1).Seconds())
	fmt.Printf("hits %d of %d, %d keys; %d misses, %d\n", hits, q, len(ks), misses, fh)
}
