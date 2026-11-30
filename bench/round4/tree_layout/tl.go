// Twin of tl.vu: the same inserts into an unbalanced BST of *Node, the same two search loops (each key
// from the result before; searches under a condition), written as a Go programmer would (loops down
// the pointers).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

type Node struct {
	key         int64
	left, right *Node
}

func lcg(x int64) int64 { return int64(uint64(x)*6364136223846793005 + 1442695040888963407) }
func shr(x int64, s uint) int64 { return int64(uint64(x) >> s) }

func insert(t **Node, key int64) {
	for *t != nil {
		n := *t
		if key < n.key {
			t = &n.left
		} else if key > n.key {
			t = &n.right
		} else {
			return
		}
	}
	*t = &Node{key: key}
}

func floorKey(t *Node, key, best int64) int64 {
	for t != nil {
		if key < t.key {
			t = t.left
		} else if key > t.key {
			best = t.key
			t = t.right
		} else {
			return t.key
		}
	}
	return best
}

func has(t *Node, key int64) bool {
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

func env(k string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(k)); err == nil {
		return v
	}
	return d
}

func main() {
	n, q := env("N", 4000000), env("Q", 2000000)
	var root *Node
	x := int64(12345)
	keys := []int64{}
	for i := 0; i < n; i++ {
		x = lcg(x)
		keys = append(keys, shr(x, 24))
		insert(&root, shr(x, 24))
	}
	t0 := time.Now()
	y := int64(999)
	acc := int64(0)
	for i := 0; i < q; i++ {
		y = lcg(y + acc)
		f := floorKey(root, shr(y, 24), -1)
		acc = (acc + f) % 1000000007
	}
	t1 := time.Now()
	hits := 0
	for i := 0; i < q; i++ {
		y = lcg(y)
		k := shr(y, 24)
		if i%2 == 0 {
			k = keys[shr(y, 33)%int64(len(keys))]
		}
		if i%5 != 0 && has(root, k) {
			hits++
		}
	}
	t2 := time.Now()
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s (chain %.3f, cond %.3f)\n", t2.Sub(t0).Seconds(), t1.Sub(t0).Seconds(), t2.Sub(t1).Seconds())
	fmt.Printf("acc %d, hits %d of %d, %d inserts\n", acc, hits, q, n)
}
