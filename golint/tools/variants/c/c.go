// Package c imports b.
package c

import "example.com/variants/b"

// All returns b's interfaces.
func All() []b.I { return []b.I{b.Make()} }
