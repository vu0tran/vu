// A scratch map per pass: filled, counted, dropped.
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
	n := arg(1, 100000)
	total := 0
	for i := 0; i < n; i++ {
		m := map[int]int{}
		for j := 0; j < 50; j++ {
			m[(i*j)%37] = j
		}
		total += len(m)
	}
	fmt.Println(total)
}
