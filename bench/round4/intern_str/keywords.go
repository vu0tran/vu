// keywords.vu's twin: each word checked against 16 keywords with a switch.
package main

import (
	"fmt"
	"io"
	"os"
	"strings"
	"time"
)

func main() {
	data, _ := io.ReadAll(os.Stdin)
	text := string(data)
	t0 := time.Now()
	var n, h int64
	for _, line := range strings.Split(text, "\n") {
		for _, w := range strings.Split(line, " ") {
			switch w {
			case "if", "else", "for", "while", "fn", "let", "var", "return", "match", "type", "in", "and", "or", "not", "break", "continue":
				n++
				h = h*31 + int64(len(w))
			}
		}
	}
	fmt.Fprintf(os.Stderr, "timed %.3f s\n", time.Since(t0).Seconds())
	fmt.Printf("%d %d\n", n, h)
}
