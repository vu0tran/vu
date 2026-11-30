// Outliers: the readings more than K standard deviations from the mean (twin of outlier.vu).
package main

import (
	"fmt"
	"math"
	"os"
	"strconv"
)

func mean(xs []float64) float64 {
	s := 0.0
	for _, x := range xs {
		s += x
	}
	return s / float64(len(xs))
}

func stdev(xs []float64) float64 {
	m := mean(xs)
	s := 0.0
	for _, x := range xs {
		s += (x - m) * (x - m)
	}
	return math.Sqrt(s / float64(len(xs)))
}

func main() {
	n := int64(20000)
	if v, err := strconv.ParseInt(os.Getenv("N"), 10, 64); err == nil {
		n = v
	}
	var xs []float64
	x := int64(12345)
	for i := int64(0); i < n; i++ {
		x = x*6364136223846793005 + 1442695040888963407
		v := float64((x>>33)%1000) / 10.0
		if (x>>20)%97 == 0 {
			v *= 4.0
		}
		xs = append(xs, v)
	}
	var out []int
	for i := range xs {
		if math.Abs(xs[i]-mean(xs)) > 2.0*stdev(xs) {
			out = append(out, i)
		}
	}
	h := int64(0)
	for _, i := range out {
		h = (h*31 + int64(i)) % 1000000007
	}
	fmt.Println(len(out), h)
}
