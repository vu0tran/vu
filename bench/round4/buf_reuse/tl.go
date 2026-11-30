// A temporary []int per pass, grown by append (a filter), read, dropped at the end of the pass.
package main

import (
	"fmt"
	"os"
	"strconv"
)

func arg(i int, d int) int {
	if len(os.Args) > i {
		v, _ := strconv.Atoi(os.Args[i])
		return v
	}
	return d
}

func main() {
	n := arg(1, 200000)
	k := arg(2, 300)
	total := 0
	for i := 0; i < n; i++ {
		var xs []int
		for j := 0; j < k; j++ {
			v := (i*7 + j*13) % 17
			if v != 3 {
				xs = append(xs, v)
			}
		}
		s := 0
		for _, x := range xs {
			s += x
		}
		total += s%1000 + len(xs)
	}
	fmt.Println(total)
}
