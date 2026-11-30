// Twin of sum.vu: the same list, the same scans, written as idiomatic Go ([]int, range loops).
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
	n, reps := env("N", 16000000), env("REPS", 20)
	var xs []int
	x := uint64(12345)
	for i := 0; i < n; i++ {
		x = x*6364136223846793005 + 1442695040888963407
		xs = append(xs, int(x>>33)%1000)
	}
	t0 := time.Now()
	s, small := 0, 0
	for r := 0; r < reps; r++ {
		for _, v := range xs {
			s += v
		}
		for _, v := range xs {
			if v < 100 {
				small++
			}
		}
	}
	fmt.Fprintf(os.Stderr, "scan loops %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s, small)
}
