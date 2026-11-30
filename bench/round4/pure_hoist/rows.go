// Rows (twin of rows.vu): the row's factor is computed in the inner loop where it's used.
package main

import (
	"fmt"
	"os"
	"strconv"
)

func steps(n int64) int64 {
	x := n
	s := int64(0)
	for x != 1 {
		if x%2 == 0 {
			x /= 2
		} else {
			x = 3*x + 1
		}
		s++
	}
	return s
}

func env(name string, d int64) int64 {
	if v, err := strconv.ParseInt(os.Getenv(name), 10, 64); err == nil {
		return v
	}
	return d
}

func main() {
	rows := env("R", 3000)
	cols := env("C", 2000)
	var grid []int64
	for r := int64(0); r < rows; r++ {
		for c := int64(0); c < cols; c++ {
			grid = append(grid, (c*steps(r+1000001))%1009)
		}
	}
	h := int64(0)
	for _, v := range grid {
		h = (h*31 + v) % 1000000007
	}
	fmt.Println(len(grid), h)
}
