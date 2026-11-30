// groupby.vu's twin: per key the count, the total and the largest amount, each in a map of its own.
package main

import (
	"fmt"
	"io"
	"os"
	"strconv"
	"strings"
	"time"
)

func main() {
	data, _ := io.ReadAll(os.Stdin)
	text := string(data)
	t0 := time.Now()
	cnt := map[string]int64{}
	tot := map[string]int64{}
	top := map[string]int64{}
	for _, line := range strings.Split(text, "\n") {
		k, vs, ok := strings.Cut(line, "\t")
		if !ok {
			continue
		}
		v, err := strconv.ParseInt(vs, 10, 64)
		if err != nil {
			v = 0
		}
		cnt[k]++
		tot[k] += v
		if v > top[k] {
			top[k] = v
		}
	}
	var sum int64
	best := ""
	var bestv int64 = -1
	for k, c := range cnt {
		t := tot[k]
		sum += c*1000003 + t*31 + top[k]
		if t > bestv || (t == bestv && k < best) {
			bestv = t
			best = k
		}
	}
	fmt.Fprintf(os.Stderr, "timed %.3f s\n", time.Since(t0).Seconds())
	fmt.Printf("%d %d %s %d\n", len(cnt), sum, best, bestv)
}
