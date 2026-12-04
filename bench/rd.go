// render: the path tracer of examples/render.vu in Go, the same algorithm. Go may fuse a*b+c into one
// rounding on arm64 (it gave the same image as the others here, on an M1 Max).
// Rows run on goroutines that share a row counter.
package main

import (
	"bufio"
	"fmt"
	"math"
	"os"
	"runtime"
	"strconv"
	"sync"
	"sync/atomic"
)

const (
	PI       = 3.141592653589793
	EPS      = 0.0001
	MaxDepth = 12
	LX0      = 0.35
	LZ0      = -0.65
	LW       = 0.3
	LE       = 14.0
	Mirror   = 1
)

type V struct{ x, y, z float64 }

func add(a, b V) V            { return V{a.x + b.x, a.y + b.y, a.z + b.z} }
func sub(a, b V) V            { return V{a.x - b.x, a.y - b.y, a.z - b.z} }
func scale(a V, s float64) V  { return V{a.x * s, a.y * s, a.z * s} }
func mul(a, b V) V            { return V{a.x * b.x, a.y * b.y, a.z * b.z} }
func dot(a, b V) float64      { return a.x*b.x + a.y*b.y + a.z*b.z }
func unit(a V) V              { return scale(a, 1.0/math.Sqrt(dot(a, a))) }

type Ball struct{ cx, cy, cz, r2 float64 }
type Look struct {
	cr, cg, cb float64
	mat        int
}

func rnd(s *uint64) float64 {
	*s += 0x9E3779B97F4A7C15
	z := *s
	z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
	z = (z ^ (z >> 27)) * 0x94D049BB133111EB
	z ^= z >> 31
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}

func seed(i uint64) uint64 {
	z := i * 0x9E3779B97F4A7C15
	z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
	z = (z ^ (z >> 27)) * 0x94D049BB133111EB
	return z ^ (z >> 31)
}

func scene() ([]Ball, []Look) {
	ss := []Ball{{0.28, 0.2, -0.62, 0.04}, {0.72, 0.2, -0.36, 0.04}}
	looks := []Look{{0.95, 0.95, 0.95, Mirror}, {0.95, 0.95, 0.95, 2}}
	for i := 0; i < 8; i++ {
		for j := 0; j < 8; j++ {
			x := 0.08 + float64(i)*0.12
			z := -0.92 + float64(j)*0.12
			r := 0.035
			ax, az, bx, bz := x-0.28, z+0.62, x-0.72, z+0.36
			if ax*ax+az*az >= 0.0625 && bx*bx+bz*bz >= 0.0625 {
				c := (i*8 + j) % 6
				ss = append(ss, Ball{x, r, z, r * r})
				looks = append(looks, Look{0.2 + 0.12*float64(c), 0.85 - 0.11*float64(c), 0.3 + 0.1*float64((c*5)%6), 0})
			}
		}
	}
	return ss, looks
}

func nearest(ss []Ball, o, d V, tmax float64) (int, float64) {
	best, tb := -1, tmax
	for k := range ss {
		s := &ss[k]
		ox, oy, oz := o.x-s.cx, o.y-s.cy, o.z-s.cz
		b := ox*d.x + oy*d.y + oz*d.z
		c := ox*ox + oy*oy + oz*oz - s.r2
		disc := b*b - c
		if disc > 0.0 {
			sq := math.Sqrt(disc)
			t := -b - sq
			if t <= EPS {
				t = -b + sq
			}
			if t > EPS && t < tb {
				tb, best = t, k
			}
		}
	}
	return best, tb
}

func blocked(ss []Ball, o, d V, dist float64) bool {
	for k := range ss {
		s := &ss[k]
		ox, oy, oz := o.x-s.cx, o.y-s.cy, o.z-s.cz
		b := ox*d.x + oy*d.y + oz*d.z
		c := ox*ox + oy*oy + oz*oz - s.r2
		disc := b*b - c
		if disc > 0.0 {
			sq := math.Sqrt(disc)
			t0, t1 := -b-sq, -b+sq
			if (t0 > EPS && t0 < dist) || (t1 > EPS && t1 < dist) {
				return true
			}
		}
	}
	return false
}

func bounce(n V, s *uint64) V {
	var a, b float64
	for {
		a = rnd(s)*2.0 - 1.0
		b = rnd(s)*2.0 - 1.0
		if a*a+b*b < 1.0 {
			break
		}
	}
	h := math.Sqrt(1.0 - a*a - b*b)
	sign := 1.0
	if n.z < 0.0 {
		sign = -1.0
	}
	p := -1.0 / (sign + n.z)
	q := n.x * n.y * p
	t1 := V{1.0 + sign*n.x*n.x*p, sign * q, -sign * n.x}
	t2 := V{q, sign + n.y*n.y*p, -n.y}
	return add(add(scale(t1, a), scale(t2, b)), scale(n, h))
}

func radiance(ss []Ball, looks []Look, o, d V, s *uint64) V {
	thr, col := V{1, 1, 1}, V{0, 0, 0}
	specular := true
	for depth := 0; depth < MaxDepth; depth++ {
		tw, wall := 1.0e30, -1
		if d.x > 0.0 {
			tw, wall = (1.0-o.x)/d.x, 0
		} else if d.x < 0.0 {
			tw, wall = -o.x/d.x, 1
		}
		if d.y > 0.0 {
			if t := (1.0 - o.y) / d.y; t < tw {
				tw, wall = t, 2
			}
		} else if d.y < 0.0 {
			if t := -o.y / d.y; t < tw {
				tw, wall = t, 3
			}
		}
		if d.z < 0.0 {
			if t := (-1.0 - o.z) / d.z; t < tw {
				tw, wall = t, 4
			}
		} else if d.z > 0.0 {
			if t := -o.z / d.z; t < tw {
				tw, wall = t, 5
			}
		}
		k, ts := nearest(ss, o, d, tw)
		n, alb, mat := V{}, V{0.75, 0.75, 0.75}, 0
		var p V
		if k >= 0 {
			b := ss[k]
			p = add(o, scale(d, ts))
			n = scale(V{p.x - b.cx, p.y - b.cy, p.z - b.cz}, 1.0/math.Sqrt(b.r2))
			alb = V{looks[k].cr, looks[k].cg, looks[k].cb}
			mat = looks[k].mat
		} else {
			if wall == 5 {
				break
			}
			p = add(o, scale(d, tw))
			switch wall {
			case 0:
				n, alb = V{-1, 0, 0}, V{0.25, 0.75, 0.25}
			case 1:
				n, alb = V{1, 0, 0}, V{0.75, 0.25, 0.25}
			case 2:
				n = V{0, -1, 0}
				if p.x > LX0 && p.x < LX0+LW && p.z > LZ0 && p.z < LZ0+LW {
					if specular {
						col = add(col, scale(thr, LE))
					}
					return col
				}
			case 3:
				n = V{0, 1, 0}
			default:
				n = V{0, 0, 1}
			}
		}
		if mat == 0 {
			if dot(n, d) > 0.0 {
				n = scale(n, -1.0)
			}
			lx := LX0 + rnd(s)*LW
			lz := LZ0 + rnd(s)*LW
			w := sub(V{lx, 1.0, lz}, p)
			dist2 := dot(w, w)
			dist := math.Sqrt(dist2)
			wn := scale(w, 1.0/dist)
			cs, cl := dot(n, wn), wn.y
			if cs > 0.0 && cl > 0.0 && !blocked(ss, p, wn, dist) {
				g := LE * cs * cl * (LW * LW) / (PI * dist2)
				col = add(col, scale(mul(thr, alb), g))
			}
			thr = mul(thr, alb)
			d = bounce(n, s)
			specular = false
		} else if mat == Mirror {
			d = sub(d, scale(n, 2.0*dot(n, d)))
			thr = mul(thr, alb)
			specular = true
		} else {
			into := dot(n, d) < 0.0
			nl, eta := n, 1.0/1.5
			if !into {
				nl, eta = scale(n, -1.0), 1.5
			}
			ddn := dot(d, nl)
			cos2t := 1.0 - eta*eta*(1.0-ddn*ddn)
			refl := sub(d, scale(nl, 2.0*ddn))
			if cos2t < 0.0 {
				d = refl
			} else {
				tdir := unit(sub(scale(d, eta), scale(nl, ddn*eta+math.Sqrt(cos2t))))
				c := 1.0 + ddn
				if !into {
					c = 1.0 - dot(tdir, n)
				}
				r0 := 0.04
				re := r0 + (1.0-r0)*c*c*c*c*c
				pr := 0.25 + 0.5*re
				if rnd(s) < pr {
					d, thr = refl, scale(thr, re/pr)
				} else {
					d, thr = tdir, scale(thr, (1.0-re)/(1.0-pr))
				}
			}
			thr = mul(thr, alb)
			specular = true
		}
		o = p
		if depth >= 3 {
			q := math.Min(math.Max(thr.x, math.Max(thr.y, thr.z)), 0.95)
			if rnd(s) >= q {
				break
			}
			thr = scale(thr, 1.0/q)
		}
	}
	return col
}

func tone(v float64) byte {
	c := math.Min(math.Max(v, 0.0), 1.0)
	return byte(int64(math.Sqrt(c)*255.0 + 0.5))
}

func main() {
	size, spp := 256, 16
	if len(os.Args) > 1 {
		size, _ = strconv.Atoi(os.Args[1])
	}
	if len(os.Args) > 2 {
		spp, _ = strconv.Atoi(os.Args[2])
	}
	ss, looks := scene()
	eye, fov := V{0.5, 0.5, 1.6}, 0.66
	img := make([]byte, size*size*3)
	var next int64 = -1
	var wg sync.WaitGroup
	for w := 0; w < runtime.GOMAXPROCS(0); w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for {
				y := int(atomic.AddInt64(&next, 1))
				if y >= size {
					return
				}
				for x := 0; x < size; x++ {
					s := seed(uint64(y*size + x + 1))
					acc := V{}
					for i := 0; i < spp; i++ {
						u := (float64(x)+rnd(&s))/float64(size) - 0.5
						v := 0.5 - (float64(y)+rnd(&s))/float64(size)
						d := unit(V{u * fov, v * fov, -1.0})
						t := -eye.z / d.z
						o := add(eye, scale(d, t))
						if o.x > 0.0 && o.x < 1.0 && o.y > 0.0 && o.y < 1.0 {
							acc = add(acc, radiance(ss, looks, o, d, &s))
						}
					}
					inv := 1.0 / float64(spp)
					px := img[(y*size+x)*3:]
					px[0], px[1], px[2] = tone(acc.x*inv), tone(acc.y*inv), tone(acc.z*inv)
				}
			}
		}()
	}
	wg.Wait()
	out := bufio.NewWriter(os.Stdout)
	fmt.Fprintf(out, "P6\n%d %d\n255\n", size, size)
	out.Write(img)
	out.Flush()
}
