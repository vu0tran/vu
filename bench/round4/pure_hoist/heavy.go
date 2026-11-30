// Heavy words (twin of heavy.vu): the weight is called in the test and again in the sum.
package main

import (
	"fmt"
	"os"
	"strconv"
	"strings"
)

func weight(w string) int64 {
	s := int64(0)
	for i := 0; i < len(w); i++ {
		c := int64(w[i])
		if c >= 97 && c <= 122 {
			s += (c - 96) * int64(i+1)
		} else {
			s++
		}
	}
	return s
}

func main() {
	n := int64(2000000)
	if v, err := strconv.ParseInt(os.Getenv("N"), 10, 64); err == nil {
		n = v
	}
	var words []string
	x := int64(12345)
	for i := int64(0); i < n; i++ {
		x = x*6364136223846793005 + 1442695040888963407
		l := 3 + ((x>>40)%12+12)%12
		var b strings.Builder
		for j := int64(0); j < l; j++ {
			b.WriteByte(byte(97 + ((x>>(j*2+3))%26+26)%26))
		}
		words = append(words, b.String())
	}
	total := int64(0)
	count := 0
	for _, w := range words {
		if weight(w) > 300 {
			total += weight(w)
			count++
		}
	}
	fmt.Println(count, total)
}
