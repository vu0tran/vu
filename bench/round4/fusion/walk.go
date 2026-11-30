// A flat 4-ary tree (children in four columns, -1 for none) walked with a stack.
package main

import (
	"fmt"
	"os"
	"strconv"
)

func arg(i int, d int) int {
	if len(os.Args) > i {
		if v, err := strconv.Atoi(os.Args[i]); err == nil {
			return v
		}
	}
	return d
}

func main() {
	n := arg(1, 1000000)
	reps := arg(2, 20)
	kid := func(k int) int {
		if k < n {
			return k
		}
		return -1
	}
	a := make([]int, n)
	b := make([]int, n)
	c := make([]int, n)
	d := make([]int, n)
	val := make([]int, n)
	for i := 0; i < n; i++ {
		a[i], b[i], c[i], d[i] = kid(4*i+1), kid(4*i+2), kid(4*i+3), kid(4*i+4)
		val[i] = i % 7
	}
	total := 0
	var stack []int
	for r := 0; r < reps; r++ {
		stack = append(stack, 0)
		for len(stack) > 0 {
			x := stack[len(stack)-1]
			stack = stack[:len(stack)-1]
			total += val[x]
			for _, ch := range []int{a[x], b[x], c[x], d[x]} {
				if ch >= 0 {
					stack = append(stack, ch)
				}
			}
		}
	}
	fmt.Println(total)
}
