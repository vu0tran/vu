// Twin of wc.vu (and of wc_rs.rs): W words drawn from D distinct, counted into a map[string]int that
// starts empty (Go's built-in map and hash; `c[w]++` stores the slice's string, no copy of its bytes).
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

func count(ws []string) map[string]int {
	c := make(map[string]int)
	for _, w := range ws {
		c[w]++
	}
	return c
}

func main() {
	d := env("D", 1000000)
	w := env("W", 2*d)
	var ws []string
	x := 12345
	for i := 0; i < w; i++ {
		x = lcg(x)
		ws = append(ws, "w"+strconv.Itoa(((x>>33)&0x3fffffff)%d))
	}
	t0 := time.Now()
	c := count(ws)
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	sq := 0
	for _, v := range c {
		sq += v * v
	}
	fmt.Println(len(c), sq)
}
