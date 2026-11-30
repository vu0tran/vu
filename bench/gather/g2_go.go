// Twin of g2.vu (and, with G2A=1 in the environment, of g2a.vu: a string field, N 4M by default), as
// g2_rs.rs is: a slice of structs read through a slice of ids, written as Go usually is.
package main

import (
	"fmt"
	"os"
	"strconv"
	"time"
)

type Item struct {
	id     int
	price  int
	weight float64
	stock  int
	tag    int
}

type ItemA struct {
	name   string
	price  int
	weight float64
	stock  int
	tag    int
}

func lcg(x int) int { return x*6364136223846793005 + 1442695040888963407 }

func total(items []Item, ids []int) int {
	s := 0
	for _, k := range ids {
		s += items[k].price
	}
	return s
}

func over(items []Item, ids []int, t int) int {
	c := 0
	for _, k := range ids {
		if items[k].stock > t {
			c++
		}
	}
	return c
}

func totalA(items []ItemA, ids []int) int {
	s := 0
	for _, k := range ids {
		s += items[k].price
	}
	return s
}

func overA(items []ItemA, ids []int, t int) int {
	c := 0
	for _, k := range ids {
		if items[k].stock > t {
			c++
		}
	}
	return c
}

func env(name string, d int) int {
	if v, err := strconv.Atoi(os.Getenv(name)); err == nil {
		return v
	}
	return d
}

func main() {
	a := env("G2A", 0) == 1
	n := env("N", 8000000)
	if a {
		n = env("N", 4000000)
	}
	reps := env("REPS", 3)
	var items []Item
	var itemsA []ItemA
	var ids []int
	x := 12345
	for i := 0; i < n; i++ {
		x = lcg(x)
		if a {
			itemsA = append(itemsA, ItemA{"", x >> 40, 1.5, (x >> 20) & 1023, i * 3})
		} else {
			items = append(items, Item{i, x >> 40, 1.5, (x >> 20) & 1023, i * 3})
		}
		ids = append(ids, ((x>>33)%n+n)%n)
	}
	t0 := time.Now()
	s := 0
	for r := 0; r < reps; r++ {
		if a {
			s += totalA(itemsA, ids)
			s += overA(itemsA, ids, 511)
		} else {
			s += total(items, ids)
			s += over(items, ids, 511)
		}
	}
	fmt.Fprintf(os.Stderr, "lookup loop %.3f s\n", time.Since(t0).Seconds())
	fmt.Println(s)
}
