// A key built per pass by fmt.Sprintf, looked up in a map and dropped.
package main

import (
	"fmt"
	"os"
	"strconv"
)

func arg(i int, d int) int {
	if len(os.Args) > i {
		v, _ := strconv.Atoi(os.Args[i])
		return v
	}
	return d
}

func main() {
	n := arg(1, 2000000)
	m := map[string]int{}
	for i := 0; i < 1000; i++ {
		m[fmt.Sprintf("user%d:item%d", i, i%7)] = i
	}
	hits, total := 0, 0
	for i := 0; i < n; i++ {
		key := fmt.Sprintf("user%d:item%d", i%1500, i%7)
		if v, ok := m[key]; ok {
			hits++
			total += v
		}
	}
	fmt.Println(hits, total)
}
