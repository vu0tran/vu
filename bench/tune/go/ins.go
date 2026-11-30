// Twin of bench/interleave/ins.vu (Go, standard library): a map[int64]int64 built from N LCG keys
// (default 16M), timed alone, then the list of the next N keys.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int64) int64 { return int64(uint64(x)*6364136223846793005 + 1442695040888963407) }

func main() {
	n := 16000000
	if v, err := strconv.Atoi(os.Getenv("N")); err == nil {
		n = v
	}
	x := int64(12345)
	t0 := time.Now()
	m := map[int64]int64{}
	for i := 0; i < n; i++ {
		x = lcg(x)
		m[x>>20] = int64(i)
	}
	t1 := time.Now()
	keys := []int64{}
	for i := 0; i < n; i++ {
		x = lcg(x)
		keys = append(keys, x>>20)
	}
	t2 := time.Now()
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s (inserts); list %.3f s\n", t1.Sub(t0).Seconds(), t2.Sub(t1).Seconds())
	fmt.Println(len(m), len(keys))
}
