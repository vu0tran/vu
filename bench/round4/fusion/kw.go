// Words checked against a keyword slice.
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
	n := arg(1, 5000000)
	vocab := []string{"if", "x", "count", "else", "for", "total", "while", "i", "return", "name", "fn", "value", "let", "j", "var", "item"}
	words := make([]string, 0, n)
	s := 12345
	for i := 0; i < n; i++ {
		s = (s*1103515245 + 12345) % 2147483648
		words = append(words, vocab[(s>>8)%len(vocab)])
	}
	hits, lens := 0, 0
	for _, w := range words {
		for _, k := range []string{"if", "else", "for", "while", "return", "fn", "let", "var", "match", "break"} {
			if w == k {
				hits++
				lens += len(k)
				break
			}
		}
	}
	fmt.Println(hits, lens)
}
