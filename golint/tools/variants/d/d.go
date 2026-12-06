// Package d imports both c and b: its b is the plain one, whatever was linted before it.
package d

import (
	"example.com/variants/b"
	"example.com/variants/c"
)

// Sum adds what the Cs among c's interfaces give.
func Sum() int {
	n := 0
	for _, i := range c.All() {
		if ci, ok := i.(b.C); ok {
			n += ci.Common()
		}
	}
	return n
}
