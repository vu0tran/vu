// Twin of find_str.vu: the same names and searches, written as idiomatic Go (slices.Index).
package main

import (
	"fmt"
	"os"
	"slices"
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
	n, q := env("N", 50000), env("Q", 50000)
	x := int64(12345)
	var names []string
	for i := int64(0); i < n; i++ {
		x = lcg(x)
		names = append(names, fmt.Sprintf("user%d", int64(uint64(x)>>33)%(2*n)))
	}
	t0 := time.Now()
	total := int64(0)
	for i := int64(0); i < q; i++ {
		x = lcg(x)
		key := fmt.Sprintf("user%d", int64(uint64(x)>>33)%(2*n))
		total += int64(slices.Index(names, key))
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(total)
}
