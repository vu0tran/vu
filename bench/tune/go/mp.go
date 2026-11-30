// Twin of bench/interleave/mp.vu (Go, standard library): a map[int64]int64 of 16M LCG keys, then
// 16M lookups from a list (half hits), the values found summed, REPS times.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int64) int64 { return int64(uint64(x)*6364136223846793005 + 1442695040888963407) }

func total(m map[int64]int64, keys []int64) int64 {
	var s int64
	for _, k := range keys {
		s += m[k]
	}
	return s
}

func main() {
	n := 16000000
	reps := 1
	if v, err := strconv.Atoi(os.Getenv("REPS")); err == nil {
		reps = v
	}
	m := map[int64]int64{}
	x, y := int64(12345), int64(12345)
	for i := 0; i < n; i++ {
		x = lcg(x)
		m[x>>20] = int64(i)
	}
	keys := []int64{}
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
	var s int64
	for r := 0; r < reps; r++ {
		s += total(m, keys)
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
