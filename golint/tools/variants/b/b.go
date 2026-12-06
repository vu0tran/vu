// Package b is tested by an external test package that imports c, which imports b: go test
// compiles c again against b with its test files ("c [b.test]").
package b

// B is what Block returns.
type B struct{ N int }

// I is an interface whose method gives one of b's types.
type I interface{ Block() *B }

// C embeds I: no type assertion between them is impossible.
type C interface {
	I
	Common() int
}

// Make returns an I.
func Make() I { return nil }
