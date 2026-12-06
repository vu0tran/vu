// Package p imports x.
package p

import "example.com/variants/x"

// All returns x's interfaces.
func All() []x.I { return []x.I{x.Make()} }
