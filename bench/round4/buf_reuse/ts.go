// A string built per line, then measured and dropped.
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
	total := 0
	for i := 0; i < n; i++ {
		var line strings.Builder
		for j := 0; j < 20; j++ {
			line.WriteString("f")
			line.WriteString(strconv.Itoa(i + j))
			line.WriteString(",")
		}
		total += len(line.String())
	}
	fmt.Println(total)
}
