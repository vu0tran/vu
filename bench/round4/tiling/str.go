// Twin of str.vu: the same 5-point blur written row by row (for i, then j), written as idiomatic Go ([][]float64).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func blur(a, b [][]float64, n int) {
	for i := 1; i < n-1; i++ {
		for j := 1; j < n-1; j++ {
			b[i][j] = (a[i-1][j] + a[i+1][j] + a[i][j-1] + a[i][j+1] + a[i][j]) * 0.2
		}
	}
}

func mat(n int, seed int64) [][]float64 {
	m := make([][]float64, 0)
	x := seed
	for i := 0; i < n; i++ {
		row := make([]float64, 0)
		for j := 0; j < n; j++ {
			x = x*6364136223846793005 + 1442695040888963407
			row = append(row, float64((x>>33)%1000)/7.0)
		}
		m = append(m, row)
	}
	return m
}

func env(k string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(k)); err == nil {
		return v
	}
	return d
}

func main() {
	n, reps := env("N", 2000), env("REPS", 10)
	a := mat(n, 1)
	b := mat(n, 2)
	t0 := time.Now()
	for r := 0; r < reps; r++ {
		blur(a, b, n)
		blur(b, a, n)
	}
	fmt.Fprintf(os.Stderr, "loop %.3f s\n", time.Since(t0).Seconds())
	s := 0.0
	for i := 0; i < n; i++ {
		for j := 0; j < n; j++ {
			s += a[i][j] * float64((i*31+j)%17)
		}
	}
	fmt.Printf("%.10f\n", s)
}
