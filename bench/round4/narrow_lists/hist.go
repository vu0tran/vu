// Twin of hist.vu: the same values in a []int, counted into a []int of 256, as idiomatic Go.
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
	n, reps := env("N", 16000000), env("REPS", 10)
	var data []int
	x := uint64(12345)
	for i := 0; i < n; i++ {
		x = x*6364136223846793005 + 1442695040888963407
		data = append(data, int(x>>33)&255)
	}
	t0 := time.Now()
	counts := make([]int, 256)
	for r := 0; r < reps; r++ {
		for _, v := range data {
			counts[v]++
		}
	}
	fmt.Fprintf(os.Stderr, "count loops %.3f s\n", time.Since(t0).Seconds())
	check := 0
	for i, c := range counts {
		check += c * (i + 1)
	}
	fmt.Println(counts[0], counts[255], check)
}
