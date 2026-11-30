// Twin of sort.vu: a []int sorted with slices.Sort, as idiomatic Go.
package main

import (
	"fmt"
	"os"
	"slices"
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
	n, reps := env("N", 8000000), env("REPS", 3)
	check := 0
	secs := 0.0
	for r := 0; r < reps; r++ {
		var xs []int
		x := uint64(12345 + r)
		for i := 0; i < n; i++ {
			x = x*6364136223846793005 + 1442695040888963407
			xs = append(xs, int(x>>33))
		}
		t0 := time.Now()
		slices.Sort(xs)
		secs += time.Since(t0).Seconds()
		for i, v := range xs {
			if i%1000 == 0 {
				check += v * (i + 1)
			}
		}
	}
	fmt.Fprintf(os.Stderr, "sorts %.3f s\n", secs)
	fmt.Println(check)
}
