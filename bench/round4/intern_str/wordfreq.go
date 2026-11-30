// wordfreq.vu's twin: a word count, one lookup per word.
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
	for _, line := range strings.Split(text, "\n") {
		for _, w := range strings.Split(line, " ") {
			if w != "" {
				cnt[w]++
			}
		}
	}
	var h int64
	for w, c := range cnt {
		h += c * int64(len(w)+7)
	}
	fmt.Fprintf(os.Stderr, "timed %.3f s\n", time.Since(t0).Seconds())
	fmt.Printf("%d %d\n", len(cnt), h)
}
