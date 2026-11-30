// Twin of gather.vu: []int values read through a []int of indices in a function, as idiomatic Go.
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

func total(xs, idx []int) int {
	s := 0
	for _, j := range idx {
		s += xs[j]
	}
	return s
}

func main() {
	n, reps := env("N", 16000000), env("REPS", 3)
	var xs, idx []int
	x := int64(12345)
	for i := 0; i < n; i++ {
		x = int64(uint64(x)*6364136223846793005 + 1442695040888963407)
		xs = append(xs, int(x>>7))
		idx = append(idx, int(((x>>33)%int64(n)+int64(n))%int64(n)))
	}
	t0 := time.Now()
	s := 0
	for r := 0; r < reps; r++ {
		s += total(xs, idx)
	}
	fmt.Fprintf(os.Stderr, "lookup loops %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
