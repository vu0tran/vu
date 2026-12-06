// Package q imports both p and x: its x is the plain one, whatever was linted before it.
package q

import (
	"example.com/variants/p"
	"example.com/variants/x"
)

// Sum adds what the Cs among p's interfaces give.
func Sum() int {
	n := 0
	for _, i := range p.All() {
		if c, ok := i.(x.C); ok {
			n += c.Common()
		}
	}
	return n
}
