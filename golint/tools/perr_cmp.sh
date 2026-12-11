#!/bin/bash
# perr_cmp.sh VGOLINT DIR...: perr.vu (vgolint perr-debug) against go/parser itself on every DIR/*.go,
# in the three modes the formatters and golangci-lint use (plain, AllErrors, PackageClauseOnly): the
# files whose error lists differ, and those fparse.vu accepts while go/parser doesn't (or the other
# way). The oracle is built from the Go below (std only, nothing fetched).
# Make cases with perr_cases.py OUT and perr_mutate.py SEED N OUT.
V=$1; shift
W=$(mktemp -d)
mkdir -p "$W/oracle"
# (Go 1.27's go/parser, as in golangci-lint v2.14.0 (built with go1.27.0): the go command switches to
# go1.27.3, found in the module cache; an older go/parser words some errors differently)
printf 'module example.com/oracle\n\ngo 1.27\n\ntoolchain go1.27.3\n' > "$W/oracle/go.mod"
cat > "$W/oracle/main.go" <<'EOF'
package main

import (
	"flag"
	"fmt"
	"go/parser"
	"go/scanner"
	"go/token"
	"os"
)

func main() {
	all := flag.Bool("a", false, "AllErrors")
	pkg := flag.Bool("p", false, "PackageClauseOnly")
	flag.Parse()
	for _, f := range flag.Args() {
		src, _ := os.ReadFile(f)
		mode := parser.ParseComments | parser.SkipObjectResolution
		if *pkg {
			mode |= parser.PackageClauseOnly
		}
		if *all {
			mode |= parser.AllErrors
		}
		_, err := parser.ParseFile(token.NewFileSet(), "", src, mode)
		fmt.Println("== " + f)
		if err == nil {
			fmt.Println("-> no errors")
			continue
		}
		list := err.(scanner.ErrorList)
		for _, e := range list {
			fmt.Println(e.Error())
		}
		fmt.Println("-> " + list.Error())
	}
}
EOF
(cd "$W/oracle" && GOFLAGS=-mod=mod GOPROXY=off go build -o oracle .) || exit 2
bad=0
for d in "$@"; do
  for m in "" -a -p; do
    find "$d" -maxdepth 1 -name '*.go' | sort | xargs "$W/oracle/oracle" $m > "$W/o.txt"
    find "$d" -maxdepth 1 -name '*.go' | sort | xargs "$V" perr-debug $m > "$W/v.txt"
    if ! cmp -s "$W/o.txt" "$W/v.txt"; then
      bad=1; echo "DIFF $d mode[$m]"; diff "$W/o.txt" "$W/v.txt" | head -20
    fi
  done
  find "$d" -maxdepth 1 -name '*.go' | sort | xargs "$V" perr-debug -f | grep -B3 DISAGREE | grep '^=='
  echo "$d: $(find "$d" -maxdepth 1 -name '*.go' | wc -l | tr -d ' ') files checked"
done
rm -rf "$W"
exit $bad
