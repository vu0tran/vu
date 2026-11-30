// Twin of g1.vu (G1H=1 in the environment: of g1h.vu), as g1_rs.rs is: the same slices, the same
// gather, written as Go usually is (a range loop over the indices, a bounds-checked index into xs).
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }

func mix(h int) int {
	h = (h ^ int(uint64(h)>>29)) * -4658895280553007687
	h = (h ^ int(uint64(h)>>32)) * -7723592293110705685
	h = (h ^ int(uint64(h)>>29)) * -4658895280553007687
	return (h ^ int(uint64(h)>>32)) * -7723592293110705685
}

func total(xs, idx []int) int {
	s := 0
	for _, j := range idx {
		s += xs[j]
	}
	return s
}

func totalH(xs, idx []int) int {
	s := 0
	for _, j := range idx {
		s += mix(xs[j])
	}
	return s
}

func env(name string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(name)); err == nil {
		return v
	}
	return d
}

func main() {
	n, reps, h := env("N", 16000000), env("REPS", 1), env("G1H", 0)
	var xs, idx []int
	x := 12345
	for i := 0; i < n; i++ {
		x = lcg(x)
		xs = append(xs, x>>7)
		idx = append(idx, ((x>>33)%n+n)%n)
	}
	t0 := time.Now()
	s := 0
	for r := 0; r < reps; r++ {
		if h == 1 {
			s += totalH(xs, idx)
		} else {
			s += total(xs, idx)
		}
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
