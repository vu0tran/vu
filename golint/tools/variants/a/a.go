// Package a imports p for a plain run before x_test's: x_test mustn't reuse that p.
package a

import "example.com/variants/p"

// Count counts p's interfaces.
func Count() int { return len(p.All()) }
