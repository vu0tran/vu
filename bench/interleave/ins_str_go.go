// Twin of ins_str.vu (and of ins_str_rs.rs): counting N string keys (default 4M, half of them
// distinct) in a map[string]int (Go's built-in map and hash), the counting loop timed alone.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func main() {
	n := 4000000
	if v, err := strconv.Atoi(os.Getenv("N")); err == nil {
		n = v
	}
	x := 12345
	var words []string
	for i := 0; i < n/2; i++ {
		x = x*6364136223846793005 + 1442695040888963407
		words = append(words, "w"+strconv.FormatUint(uint64(x)>>24, 10))
	}
	var order []string
	for i := 0; i < n; i++ {
		order = append(order, words[(i/2+(i%2)*500000)%(n/2)])
	}
	t0 := time.Now()
	m := make(map[string]int)
	for _, w := range order {
		m[w]++
	}
	t1 := time.Now()
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s (counts)\n", t1.Sub(t0).Seconds())
	s := 0
	for _, w := range words {
		s += m[w]
	}
	fmt.Println(len(m), s)
}
