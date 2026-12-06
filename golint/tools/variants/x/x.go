// Package x is tested by an external test package that imports p, which imports x: go test
// compiles p again against x with its test files ("p [x.test]").
package x

// B is what Block returns.
type B struct{ N int }

// I is an interface whose method gives one of x's types.
type I interface{ Block() *B }

// C embeds I: no type assertion between them is impossible.
type C interface {
	I
	Common() int
}

// Make returns an I.
func Make() I { return nil }
