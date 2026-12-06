package b_test

import (
	"testing"

	"example.com/variants/b"
	"example.com/variants/c"
)

func TestAll(t *testing.T) {
	n := 0
	for _, i := range c.All() {
		if ci, ok := i.(b.C); ok {
			n += ci.Common()
		}
	}
	if n != 0 {
		t.Fatal(n)
	}
}
