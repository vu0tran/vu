// Twin of ins.vu (and of ins_rs.rs): building a map[int]int of N LCG keys (default 16M), the insert
// loop timed alone, then the slice of keys built the same way.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }

func main() {
	n := 16000000
	if v, err := strconv.Atoi(os.Getenv("N")); err == nil {
		n = v
	}
	x := 12345
	t0 := time.Now()
	m := make(map[int]int)
	for i := 0; i < n; i++ {
		x = lcg(x)
		m[x>>20] = i
	}
	t1 := time.Now()
	var keys []int
	for i := 0; i < n; i++ {
		x = lcg(x)
		keys = append(keys, x>>20)
	}
	t2 := time.Now()
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s (inserts); list %.3f s\n", t1.Sub(t0).Seconds(), t2.Sub(t1).Seconds())
	fmt.Println(len(m), len(keys))
}
