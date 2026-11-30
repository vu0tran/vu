// Twin of join.vu (and of join_rs.rs): a map[string]int from key to build row (Go's built-in map
// and hash), probed by the probe side's keys.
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

func join(rows map[string]int, amount []int, keys []string, qty []int) int {
	s := 0
	for i, k := range keys {
		if r, ok := rows[k]; ok {
			s += amount[r] * qty[i]
		}
	}
	return s
}

func main() {
	n, p := env("N", 1000000), env("P", 4000000)
	rows := make(map[string]int)
	var amount []int
	x := 777
	for i := 0; i < n; i++ {
		x = lcg(x)
		id := ((x >> 33) & 0x3fffffff) % (2 * n)
		k := "c" + strconv.Itoa(id)
		if _, ok := rows[k]; ok {
			continue
		}
		rows[k] = len(amount)
		amount = append(amount, id%1000+1)
	}
	var keys []string
	var qty []int
	y := 4242
	for i := 0; i < p; i++ {
		y = lcg(y)
		keys = append(keys, "c"+strconv.Itoa(((y>>33)&0x3fffffff)%(2*n)))
		qty = append(qty, i%7+1)
	}
	t0 := time.Now()
	s := join(rows, amount, keys, qty)
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(len(rows), s)
}
