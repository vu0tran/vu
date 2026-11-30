// Twin of bench/strmap/dict.vu (Go, standard library): N Str keys "key0".."key{N-1}" in a
// map[string]int64, then Q lookups of keys drawn from 2N (half hits), the values found summed.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int64) int64 { return int64(uint64(x)*6364136223846793005 + 1442695040888963407) }

func lookups(m map[string]int64, ps []string) int64 {
	var s int64
	for _, k := range ps {
		s += m[k]
	}
	return s
}

func main() {
	env := func(k string, d int64) int64 {
		if v, err := strconv.ParseInt(os.Getenv(k), 10, 64); err == nil {
			return v
		}
		return d
	}
	n, q := env("N", 1000000), env("Q", 8000000)
	m := map[string]int64{}
	for i := int64(0); i < n; i++ {
		m["key"+strconv.FormatInt(i, 10)] = i
	}
	ps := []string{}
	x := int64(12345)
	for i := int64(0); i < q; i++ {
		x = lcg(x)
		ps = append(ps, "key"+strconv.FormatInt(((x>>33)&1073741823)%(2*n), 10))
	}
	t0 := time.Now()
	s := lookups(m, ps)
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
