// (bench/interleave/mp_go.go, with REPS 8 by default: the twin of pf_map.vu and pf_map.rs)
// A map[int]int of 16M LCG keys (Go's built-in map and hash), then 16M lookups from a slice (half
// hits), summing the values found, REPS times (default 8).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }

func total(m map[int]int, keys []int) int {
	s := 0
	for _, k := range keys {
		s += m[k]
	}
	return s
}

func main() {
	const n = 16000000
	reps := 8
	if v, err := strconv.Atoi(os.Getenv("REPS")); err == nil {
		reps = v
	}
	m := make(map[int]int)
	x, y := 12345, 12345
	for i := 0; i < n; i++ {
		x = lcg(x)
		m[x>>20] = i
	}
	var keys []int
	for i := 0; i < n; i++ {
		if i%2 == 0 {
			y = lcg(y)
			keys = append(keys, y>>20)
		} else {
			x = lcg(x)
			keys = append(keys, x>>20)
		}
	}
	t0 := time.Now()
	s := 0
	for r := 0; r < reps; r++ {
		s += total(m, keys)
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
