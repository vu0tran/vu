// Life-style neighbor counts over a w x w grid: each cell's eight neighbors through a slice of offsets.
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
	w := arg(1, 1000)
	reps := arg(2, 30)
	g := make([]int, 0, w*w)
	s := 12345
	for i := 0; i < w*w; i++ {
		s = (s*1103515245 + 12345) % 2147483648
		g = append(g, s%3)
	}
	total := 0
	for r := 0; r < reps; r++ {
		for y := 1; y < w-1; y++ {
			for x := 1; x < w-1; x++ {
				i := y*w + x
				live := 0
				for _, d := range []int{-1, 1, -w, w, -w - 1, -w + 1, w - 1, w + 1} {
					if g[i+d] == 1 {
						live++
					}
				}
				if live == 3 || (live == 2 && g[i] == 1) {
					total++
				}
			}
		}
	}
	fmt.Println(total)
}
