// vocab.vu's twin: each word's count, its first and its last position, in three maps.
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
	cnt := map[string]int64{}
	first := map[string]int64{}
	last := map[string]int64{}
	var pos int64
	for _, line := range strings.Split(text, "\n") {
		for _, w := range strings.Split(line, " ") {
			if w == "" {
				continue
			}
			if _, ok := first[w]; ok {
				last[w] = pos
			} else {
				first[w] = pos
			}
			cnt[w]++
			pos++
		}
	}
	var a, b int64
	for w, c := range cnt {
		a += c * (first[w] + 1)
		l, ok := last[w]
		if !ok {
			l = first[w]
		}
		b += l * c
	}
	fmt.Fprintf(os.Stderr, "timed %.3f s\n", time.Since(t0).Seconds())
	fmt.Printf("%d %d %d %d\n", len(cnt), pos, a, b)
}
