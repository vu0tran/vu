// Twin of g3.vu (and of g3_rs.rs): the same random graph as a [][]int, the same breadth-first
// searches level by level (a []bool of seen vertices, the next frontier appended), as Go is usually
// written.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }

func bfs(adj [][]int, src int) int {
	seen := make([]bool, len(adj))
	frontier := []int{src}
	seen[src] = true
	total, level := 0, 0
	for len(frontier) > 0 {
		var next []int
		for _, v := range frontier {
			for _, w := range adj[v] {
				if !seen[w] {
					seen[w] = true
					next = append(next, w)
				}
			}
		}
		level++
		total += level*len(next) + len(next)
		frontier = next
	}
	return total
}

func env(name string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(name)); err == nil {
		return v
	}
	return d
}

func main() {
	n, d, reps := env("N", 4000000), env("D", 8), env("REPS", 3)
	var adj [][]int
	x := 12345
	for i := 0; i < n; i++ {
		var es []int
		for j := 0; j < d; j++ {
			x = lcg(x)
			es = append(es, ((x>>33)%n+n)%n)
		}
		adj = append(adj, es)
	}
	t0 := time.Now()
	s := 0
	for r := 0; r < reps; r++ {
		s += bfs(adj, r*7919%n)
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
