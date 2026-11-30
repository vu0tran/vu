// Twin of graph.vu: the same graph in two []int (offsets and targets), distances in a []int, the
// queue a []int with a head and a tail, as idiomatic Go.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func env(k string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(k)); err == nil {
		return v
	}
	return d
}

func main() {
	n, d, srcs := env("N", 4000000), env("D", 8), env("S", 4)
	off := []int{0}
	var tgt []int
	x := uint64(12345)
	for v := 0; v < n; v++ {
		x = x*6364136223846793005 + 1442695040888963407
		deg := int(x>>33) % (2*d + 1)
		for k := 0; k < deg; k++ {
			x = x*6364136223846793005 + 1442695040888963407
			tgt = append(tgt, int(x>>33)%n)
		}
		off = append(off, len(tgt))
	}
	t0 := time.Now()
	dist := make([]int, n)
	q := make([]int, n)
	check := 0
	for s := 0; s < srcs; s++ {
		for i := range dist {
			dist[i] = -1
		}
		start := (s * 7919) % n
		dist[start] = 0
		q[0] = start
		head, tail := 0, 1
		for head < tail {
			v := q[head]
			head++
			dv := dist[v] + 1
			for _, w := range tgt[off[v]:off[v+1]] {
				if dist[w] < 0 {
					dist[w] = dv
					q[tail] = w
					tail++
				}
			}
		}
		sum, far := 0, 0
		for _, dd := range dist {
			if dd > far {
				far = dd
			}
			if dd > 0 {
				sum += dd
			}
		}
		check += tail*1000003 + sum*101 + far
	}
	fmt.Fprintf(os.Stderr, "searches %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(len(tgt), check)
}
