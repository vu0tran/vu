// Membership in a literal slice of consts.
package main

import (
	"fmt"
	"os"
	"slices"
	"strconv"
)

const (
	nIf     = 3
	nFor    = 7
	nWhile  = 11
	nDo     = 19
	nSwitch = 23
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
	var kinds []int
	var words []string
	s := 12345
	for i := 0; i < n; i++ {
		s = (s*1103515245 + 12345) % 2147483648
		kinds = append(kinds, (s>>8)%32)
		words = append(words, vocab[(s>>13)%len(vocab)])
	}
	loops := 0
	for _, k := range kinds {
		if slices.Contains([]int{nIf, nFor, nWhile, nDo, nSwitch}, k) {
			loops++
		}
	}
	kw := 0
	for _, w := range words {
		if slices.Contains([]string{"if", "else", "for", "while", "return", "fn", "let", "var"}, w) {
			kw++
		}
	}
	fmt.Println(loops, kw)
}
