// (bench/interleave/chain_go.go: the twin of chain.vu and chain.rs)
// Twin of chain.vu (and of chain_rs.rs): the same lists ([]int), the same walks and finds, as Go loops.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }
func sh(x int) int  { return int(uint64(x) >> 33) }

func walk(next []int, start, steps int) int {
	c := start
	for s := 0; s < steps; s++ {
		c = next[c]
	}
	return c
}

func find(parent []int, x int) int {
	r := x
	for parent[r] != r {
		r = parent[r]
	}
	return r
}

func env(name string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(name)); err == nil {
		return v
	}
	return d
}

func main() {
	n, q, steps := env("N", 16000000), env("Q", 2000000), env("STEPS", 8)
	// a random cycle: a shuffled order of the slots, each pointing at the next
	perm := make([]int, n)
	for i := range perm {
		perm[i] = i
	}
	x := 77
	for i := n - 1; i > 0; i-- {
		x = lcg(x)
		j := sh(x) % (i + 1)
		perm[i], perm[j] = perm[j], perm[i]
	}
	next := make([]int, n)
	for k := 0; k < n; k++ {
		next[perm[k]] = perm[(k+1)%n]
	}
	parent := make([]int, n)
	for k := 1; k < n; k++ {
		x = lcg(x)
		if k%1000 == 0 {
			parent[k] = k
		} else {
			parent[k] = sh(x) % k
		}
	}
	starts := make([]int, 0, q)
	for i := 0; i < q; i++ {
		x = lcg(x)
		starts = append(starts, sh(x)%n)
	}
	t0 := time.Now()
	a := 0
	for _, s := range starts {
		a += walk(next, s, steps)
	}
	t1 := time.Now()
	b := 0
	for _, s := range starts {
		b += find(parent, s)
	}
	t2 := time.Now()
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s (walk %.3f, find %.3f)\n", t2.Sub(t0).Seconds(), t1.Sub(t0).Seconds(), t2.Sub(t1).Seconds())
	fmt.Printf("%d %d\n", a, b)
}
