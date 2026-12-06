package x_test

import (
	"testing"

	"example.com/variants/p"
	"example.com/variants/x"
)

func TestAll(t *testing.T) {
	n := 0
	for _, i := range p.All() {
		if c, ok := i.(x.C); ok {
			n += c.Common()
		}
	}
	if n != 0 {
		t.Fatal(n)
	}
}
