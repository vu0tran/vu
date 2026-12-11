# perr_cases.py OUT: hand-written broken files for perr.vu (numbers, escapes, //line directives, bytes,
# parser error paths, many errors, errors at EOF)
import os, sys
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
def w(name, data):
    mode = 'wb' if isinstance(data, bytes) else 'w'
    with open(os.path.join(out, name), mode) as f: f.write(data)

nums = ["0x_1","1_","0_","08","08.5","0b","0o",".5e","1p3","0x1p","1.e5i","0X","0B1","0O7","09i","0_9","0x1.p-2","0x.p1","0x1e","1__0","0b_","0o_8","0b102","0x1P+","1e+","1E-x","0.","0x1.8p1i","00","0778","1_000_000","0b1_","0x_","0__1","1.5_e3","1._5","0xg","0b2","0o9i","1i_",".e1","0.0.0","1..2"]
for k, i in enumerate(range(0, len(nums), 4)):
    w('n%02d.go' % k, "package m\n" + "".join("var v%d = %s\n" % (j, x) for j, x in enumerate(nums[i:i+4])))
BS = "\\"
escs = ["'"+BS+"u12'", "'"+BS+"U00110000'", "'"+BS+"xZZ'", "'"+BS+"''", "'"+BS+"\"'", "\""+BS+"'\"", "'"+BS+"400'", "'"+BS+"377'", "'"+BS+"08'",
        "'"+BS+"uD800'", "'"+BS+"uDFFF'", "'"+BS+"U0010FFFF'", "'"+BS+"x0'", "'"+BS+"'", "'"+BS+BS+"'", "'"+BS+"a"+BS+"b'", "\""+BS+"z\"",
        "\""+BS+"u00e9"+BS+"U0001F600\"", "\""+BS+"uZZZZ\"", "\""+BS+"x4\"", "\""+BS+"1\"", "\""+BS+"12\"", "\""+BS+"123\"", "'ab", "'", "\""+BS, "'"+BS+"U'"]
for k, i in enumerate(range(0, len(escs), 3)):
    w('e%02d.go' % k, "package m\n" + "".join("var v%d = %s\n" % (j, x) for j, x in enumerate(escs[i:i+3])))
L = [
 "//line :10\nvar x = )\n", "//line C:foo.go:10\nvar x = )\n", "//line foo.go:10:0\nvar x = )\n", "//line foo.go:0:5\nvar x = )\n",
 "//line foo.go:2000000000\nvar x = )\n", "//line foo.go:10:2000000000\nvar x = )\n", "var a = 1 /*line foo.go:5:7*/ + )\n", "  //line foo.go:10\nvar x = )\n",
 "//line foo.go:10\r\nvar x = )\n", "/*line foo.go:10*/var x = )\n", "/*line foo.go:10:3*/\nvar x = )\n", "//line ../a/./b.go:4\nvar x = )\n",
 "//line foo.go:\nvar x = )\n", "//line foo.go:-1\nvar x = )\n", "//line foo.go:+3\nvar x = )\n", "//line foo.go:00012:003\nvar x = )\n",
 "//line foo.go:99999999999999999999\nvar x = )\n", "//line foo.go:18446744073709551615\nvar x = )\n", "//line foo.go:1:1\n//line bar.go:7\nvar x = )\nvar y = )\n",
 "//line foo.go:10\n\n\n\nvar x = )\n", "/*line foo.go:10:5*/var x\n= )\n", "//line foo.go:10:5\nvar x = )\n", "//linefoo.go:10\nvar x = )\n", "//line  foo.go:10\nvar x = )\n",
 "//line foo.go:10\n", "//line foo.go:10", "var x = 1 //line foo.go:10\nvar y = )\n", "/*line foo.go:3:4\n*/ var x = )\n",
 "//line /a/b/../c.go:5:9\nvar x = )\n", "//line a:b:c:7:8\nvar x = )\n", "//line :7:8\nvar x = )\n", "//line foo.go:1073741824\nvar x = )\n", "//line foo.go:1073741825\nvar x = )\n",
]
for i, x in enumerate(L): w('l%02d.go' % i, "package m\n" + x)
B = [b"\xef\xbb\xbf\xef\xbb\xbfpackage m\n", b"package m\n// c \xff\n/* \x00 */\nvar s = \"\xff\x00\"\nvar r = '\xff'\nvar q = `\x00\xff`\n",
     b"package m\nvar x = 1 \xef\xbb\xbf+ 2\n", b"package m\nvar \xef\xbb\xbfx = 1\n", b"\xfe\xff\x00p", b"\xff\xfe", b"\xff", b"package m\nvar x = '\xc3\xa9'\nvar y = '\xc3'\n",
     b"package m\nvar x = \"\xed\xa0\x80\"\nvar \xed\xa0\x80 = 1\n", b"package m\nvar x\xf4\x90\x80\x80 = 1\n", b"package m\nvar x = 1\x00\x00\x00\n", b"package m\x00\n",
     b"package m\nfunc f() {\n\tx := 1 \xe2\x80\xa8 2\n}\n", b"package m\nvar x = `a\r\nb\r` + `\r`\nvar y = )\n", b"package m\n/* a\r\n b */ var x = )\n", b"package m\r\n//line foo.go:4\r\nvar x = )\r\n",
     b"package m\nvar x = \"\xc0\x80\"\nvar y\xc0\x80 = 1\n", b"package m\nvar x\xe0\x80 = 1\n", b"package m\nvar x = 1 // \xef\xbb\xbf\nvar y = )\n"]
for i, x in enumerate(B): w('b%02d.go' % i, x)
P = [
 "type T[P *C] int\n", "type T[P *C|D] int\n", "type T[P (C)] int\n", "type A [N]int\n", "type B[N * M]int\n", "type B[N * M,]int\n", "type C[P any,] int\n", "type D[] int\n", "type E[P, Q] int\n", "type F[P ~int] int\n", "type G[P ~int|] int\n", "type H[*P] int\n",
 "func (r *T[P]) M() {}\nfunc (r T[]) N() {}\nfunc (r T[P Q]) O() {}\n", "func (T) (M)() {}\n", "func () M() {}\n", "func (a, b T) M() {}\n",
 "func f() { for range x {}; for k := range {}; for k, v = range y {}; for a, b, c = range z {} }\n",
 "func f() { select { default: case x <- 1: case <-y: case z = <-w: case p, q := <-r, s: } }\n",
 "func f() { L: }\nfunc g() { L: M: }\nfunc h() { goto; break L L }\n",
 "func f() { if x {} else for {} }\n", "func f() { switch x := y.(type); z {} ; switch y.(type) := x {} }\n",
 "func f() { if (T{}) == x {} ; if x == (T{}) {} ; for _ = range []T{} {} ; if x := (T{}); x.y {} }\n",
 "var x = [...]int{1,2,3}\nvar y = [...]int\nvar z [...]int\n", "var x = map[]int{}\nvar y = map[int]\nvar z = chan<- <-chan int(nil)\n",
 "var x = func[T any]() {}\nvar y = interface{ m() int; n[P any](); }{}\n", "var x = struct{ *(T); (*T); (T); a, b c, d }{}\n",
 "func f(a ...int, b ...int) {}\nfunc g(...int) (r ...int) {}\nfunc h[T ...any]() {}\n", "func f(a, b) {}\nfunc g(a b, c) {}\nfunc h(a, b c, d) {}\nfunc i(int, b c) {}\n",
 "func f() { x.(type) ; y := x.(type) }\n", "func f() { go func() {}; defer (g()) ; go g ; defer recover() }\n", "func f() { a, b := c, d := e }\n", "func f() { a[1:2:3:4] = 1; b[:] = 2; c[::] = 3; d[1:] = 4; e[1::] = 5 }\n",
 "func f() { x := a.b.(c).d[e][f:g](h...)(i, j...)[k:l:m] }\n", "func f() { <-<-<-chan int(nil); x := <-chan <-chan <-chan int(nil) }\n", "var x = -!^&*~+1\n", "func f() { x++ ; x-- ; x+++y; x =+ 1; x := := 1 }\n",
 "func f() {\n\tswitch {\n\tcase 1, 2,\n\t}\n}\n", "func f() {\n\tx := []int{\n\t\t1,\n\t\t2\n\t}\n}\n", "func f(\n\ta int,\n\tb int\n) {}\n", "func f() {\n\tg(\n\t\t1,\n\t\t2\n\t)\n}\n",
 "import \"a\"\nimport (\n\t\"b\"\n\tc \"d\"\n\t. \"e\"\n\t_ \"f\"\n\tg\n\t3\n)\n", "import ()\nimport (\n)\nimport x\n", "func f() { import \"x\" }\n", "const (\n\ta = iota\n\tb\n\tc int\n\td = \n)\n",
 "type ( a; b int; c = ; d[T] )\n", "var ( a; b = ; c, d int = 1 )\n", "func f() { var x int = 1, 2; const y; type z }\n", "func f() int { return 1, }\n",
 "func f() { if x := 1 {} }\n", "func f() { if ; x {} ; if x; {} ; for ;; {} ; for x;; {} ; for ;x; {} ; for ;;x {} ; for x := 0; x < 1; x++; {} }\n", "func f() { for x := range y; {} }\n",
 "func f() {\n\tif x\n\t{\n\t}\n\tfor x\n\t{\n\t}\n\tswitch x\n\t{\n\t}\n}\n", "func f()\n{\n}\nfunc g();\n{\n}\n",
 "type I interface { (T); *T; ~int | ~string; m(); T[int]; p.Q; p.R[int] }\n", "type S struct { a.b; *a.b; a.b[c]; *a.b[c, d]; [3]int; []x; map[a]b }\n",
 "func f() { x := T[int]{}; y := T[]{}; z := (T[int]){} ; w := p.T[int, string]{} }\n", "func f() { switch x.(type) { case int: case: default: } }\n",
 "var x = a[b,]\nvar y = a[b, c,]\nvar z = a[,]\n", "func f[P interface{ m() }, Q ~[]P | ~map[P]Q]() {}\n", "type T[P any] = []P\ntype U[P] = int\n",
]
for i, x in enumerate(P): w('p%02d.go' % i, "package m\n" + x)
w('m00.go', "package m\nvar x = " + ") " * 30 + "\n")
w('m01.go', "package m\n" + "".join("var x%d = )\n" % i for i in range(12)))
w('m02.go', "package m\n" + "".join("var x%d = )\n" % i for i in range(11)))
w('m03.go', "package m\n" + "".join("var x%d = @\n" % i for i in range(30)))
w('m04.go', "package m\nfunc f() {\n\tx := ")
w('m05.go', "package m\nfunc f() {\n\tx := 1")
w('m06.go', "package m\nfunc f() { /* ")
w('m07.go', "package m\nvar s = \"")
w('m08.go', "package m\nvar s = '" + BS)
w('m09.go', "package m\nvar s = 0x")
w('m10.go', "package m\nfunc f[")
w('m11.go', "package m\ntype T struct {")
w('m12.go', "package m\nvar x = []int{1, 2,")
w('m13.go', "package m\n" + "".join("var x%d = 0x\n" % i for i in range(15)))
w('m14.go', "package m\nvar x = \"" + (BS + "q") * 20 + "\"\n" + "".join("var x%d = )\n" % i for i in range(12)))
w('m15.go', "package m\nvar x = 1 // c")
w('m16.go', "package m\nvar x = 1 /* c */")
w('m17.go', "package m\nvar x = 1 /* c\n*/")
w('m18.go', "package m\nfunc f() { return /* a\nb */ x }\n")
