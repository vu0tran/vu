// Twin of bench/gather/g1.vu (Go, standard library): xs[idx[i]] over N Ints (default 16M) and N random
// indices, REPS times, summed with wrapping adds.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int64) int64 { return int64(uint64(x)*6364136223846793005 + 1442695040888963407) }

func total(xs []int64, idx []int64) int64 {
	var s int64
	for _, j := range idx {
		s += xs[j]
	}
	return s
}

func main() {
	env := func(k string, d int) int {
		if v, err := strconv.Atoi(os.Getenv(k)); err == nil {
			return v
		}
		return d
	}
	n, reps := env("N", 16000000), env("REPS", 1)
	xs := []int64{}
	idx := []int64{}
	x := int64(12345)
	for i := 0; i < n; i++ {
		x = lcg(x)
		xs = append(xs, x>>7)
		idx = append(idx, ((x>>33)%int64(n)+int64(n))%int64(n))
	}
	t0 := time.Now()
	var s int64
	for r := 0; r < reps; r++ {
		s += total(xs, idx)
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
