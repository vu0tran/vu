// Twin of fw.vu: Floyd-Warshall, d[i][j] = min(d[i][j], d[i][k] + d[k][j]), written as idiomatic Go ([][]float64).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func fw(d [][]float64, n int) {
	for k := 0; k < n; k++ {
		for i := 0; i < n; i++ {
			for j := 0; j < n; j++ {
				d[i][j] = min(d[i][j], d[i][k]+d[k][j])
			}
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
			row = append(row, float64(((x>>33)%1000+1000)%1000)/7.0)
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
	n, reps := env("N", 500), env("REPS", 1)
	d := mat(n, 1)
	t0 := time.Now()
	for r := 0; r < reps; r++ {
		fw(d, n)
	}
	fmt.Fprintf(os.Stderr, "loop %.3f s\n", time.Since(t0).Seconds())
	s := 0.0
	for i := 0; i < n; i++ {
		for j := 0; j < n; j++ {
			s += d[i][j] * float64((i*31+j)%17)
		}
	}
	fmt.Printf("%.10f\n", s)
}
