// A []string per pass: a line's fields copied out and kept for the pass, then dropped.
package main

import (
	"fmt"
	"os"
	"strconv"
	"strings"
)

func arg(i int, d int) int {
	if len(os.Args) > i {
		v, _ := strconv.Atoi(os.Args[i])
		return v
	}
	return d
}

func main() {
	n := arg(1, 300000)
	var lines []string
	for i := 0; i < 100; i++ {
		var l strings.Builder
		for j := 0; j < (i%13)+3; j++ {
			fmt.Fprintf(&l, "w%d ", i*j%97)
		}
		lines = append(lines, l.String())
	}
	total := 0
	for i := 0; i < n; i++ {
		line := lines[i%100]
		var words []string
		start := 0
		for j := 0; j < len(line); j++ {
			if line[j] == ' ' {
				if j > start {
					words = append(words, strings.Clone(line[start:j]))
				}
				start = j + 1
			}
		}
		longest := 0
		for _, w := range words {
			if len(w) > longest {
				longest = len(w)
			}
		}
		total += len(words)*10 + longest
	}
	fmt.Println(total)
}
