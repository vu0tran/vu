// Twin of any_float.vu: the same Floats and searches, written as idiomatic Go (a range loop).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func env(k string, d int64) int64 {
	if v, err := strconv.ParseInt(os.Getenv(k), 10, 64); err == nil {
		return v
	}
	return d
}

func lcg(x int64) int64 { return int64(uint64(x)*6364136223846793005 + 1442695040888963407) }

func main() {
	n, q := env("N", 100000), env("Q", 100000)
	x := int64(12345)
	var xs []float64
	for i := int64(0); i < n; i++ {
		x = lcg(x)
		xs = append(xs, float64(int64(uint64(x)>>33)%(2*n))*0.25)
	}
	t0 := time.Now()
	hits := 0
	for i := int64(0); i < q; i++ {
		x = lcg(x)
		key := float64(int64(uint64(x)>>33)%(2*n)) * 0.25
		found := false
		for _, v := range xs {
			if v == key {
				found = true
				break
			}
		}
		if found {
			hits++
		}
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(hits)
}
