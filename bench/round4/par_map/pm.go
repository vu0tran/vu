// pm.vu in Go: loops appending to slices, in order; with "go" as a fourth argument, the version a Go
// programmer would write with goroutines: the range split into one part per CPU, each goroutine
// filling its own slice (a map writes its part of a preallocated slice), the parts joined in order.
//   pm KERNEL N REPS [go]
package main

import (
	"fmt"
	"os"
	"runtime"
	"strconv"
	"sync"
)

func steps(n int64) int64 {
	x, c := n, int64(0)
	for x != 1 {
		if x%2 == 0 {
			x = x / 2
		} else {
			x = 3*x + 1
		}
		c++
	}
	return c
}

func isPrime(n int64) bool {
	if n < 2 {
		return false
	}
	if n%2 == 0 {
		return n == 2
	}
	for d := int64(3); d*d <= n; d += 2 {
		if n%d == 0 {
			return false
		}
	}
	return true
}

func collatz(n int64) []int64 {
	var out []int64
	for i := int64(1); i <= n; i++ {
		out = append(out, steps(i))
	}
	return out
}

func primes(n int64) []int64 {
	var ps []int64
	for i := int64(0); i < n; i++ {
		if isPrime(i) {
			ps = append(ps, i)
		}
	}
	return ps
}

func strs(xs []int64) []string {
	var out []string
	for _, x := range xs {
		out = append(out, strconv.FormatInt(x, 10)+":"+strconv.FormatInt(x*x%977, 10))
	}
	return out
}

func cheap(xs []int64) []int64 {
	var out []int64
	for _, x := range xs {
		out = append(out, x*3+1)
	}
	return out
}

// parts splits 0..n into one range per CPU and runs f on each in its own goroutine.
func parts(n int64, f func(w int, lo, hi int64)) int {
	k := runtime.NumCPU()
	var wg sync.WaitGroup
	for w := 0; w < k; w++ {
		lo, hi := n*int64(w)/int64(k), n*int64(w+1)/int64(k)
		wg.Add(1)
		go func(w int, lo, hi int64) {
			defer wg.Done()
			f(w, lo, hi)
		}(w, lo, hi)
	}
	wg.Wait()
	return k
}

func collatzGo(n int64) []int64 {
	out := make([]int64, n)
	parts(n, func(_ int, lo, hi int64) {
		for i := lo; i < hi; i++ {
			out[i] = steps(i + 1)
		}
	})
	return out
}

func primesGo(n int64) []int64 {
	got := make([][]int64, runtime.NumCPU())
	parts(n, func(w int, lo, hi int64) {
		for i := lo; i < hi; i++ {
			if isPrime(i) {
				got[w] = append(got[w], i)
			}
		}
	})
	var ps []int64
	for _, g := range got {
		ps = append(ps, g...)
	}
	return ps
}

func strsGo(xs []int64) []string {
	out := make([]string, len(xs))
	parts(int64(len(xs)), func(_ int, lo, hi int64) {
		for i := lo; i < hi; i++ {
			x := xs[i]
			out[i] = strconv.FormatInt(x, 10) + ":" + strconv.FormatInt(x*x%977, 10)
		}
	})
	return out
}

func cheapGo(xs []int64) []int64 {
	out := make([]int64, len(xs))
	parts(int64(len(xs)), func(_ int, lo, hi int64) {
		for i := lo; i < hi; i++ {
			out[i] = xs[i]*3 + 1
		}
	})
	return out
}

func ck(xs []int64) int64 {
	s := int64(0)
	for _, v := range xs {
		s = (s*31 + v) % 1000000007
	}
	return s
}

func main() {
	kernel := "collatz"
	n, reps := int64(1000000), int64(1)
	if len(os.Args) > 1 {
		kernel = os.Args[1]
	}
	if len(os.Args) > 2 {
		n, _ = strconv.ParseInt(os.Args[2], 10, 64)
	}
	if len(os.Args) > 3 {
		reps, _ = strconv.ParseInt(os.Args[3], 10, 64)
	}
	par := len(os.Args) > 4 && os.Args[4] == "go"
	var xs []int64
	for i := int64(0); i < n; i++ {
		xs = append(xs, i*7+3)
	}
	total := int64(0)
	for r := int64(0); r < reps; r++ {
		var c int64
		switch kernel {
		case "collatz":
			if par {
				c = ck(collatzGo(n))
			} else {
				c = ck(collatz(n))
			}
		case "primes":
			if par {
				c = ck(primesGo(n))
			} else {
				c = ck(primes(n))
			}
		case "strs":
			var ss []string
			if par {
				ss = strsGo(xs)
			} else {
				ss = strs(xs)
			}
			for _, t := range ss {
				c = (c*31 + int64(len(t)) + int64(t[len(t)-1])) % 1000000007
			}
		default:
			if par {
				c = ck(cheapGo(xs))
			} else {
				c = ck(cheap(xs))
			}
		}
		total = (total + c) % 1000000007
	}
	fmt.Printf("%s %d %d: %d\n", kernel, n, reps, total)
}
