// Twin of dict.vu (and of dict_rs.rs): map[string]int (Go's built-in map and hash), N keys
// "key0".."key{N-1}", then Q lookups from a slice of keys drawn from 2N (half hits).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }

func env(name string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(name)); err == nil {
		return v
	}
	return d
}

func lookups(m map[string]int, ps []string) int {
	s := 0
	for _, k := range ps {
		s += m[k]
	}
	return s
}

func main() {
	n, q := env("N", 1000000), env("Q", 8000000)
	m := make(map[string]int)
	for i := 0; i < n; i++ {
		m["key"+strconv.Itoa(i)] = i
	}
	var ps []string
	x := 12345
	for i := 0; i < q; i++ {
		x = lcg(x)
		ps = append(ps, "key"+strconv.Itoa(((x>>33)&0x3fffffff)%(2*n)))
	}
	t0 := time.Now()
	s := lookups(m, ps)
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
