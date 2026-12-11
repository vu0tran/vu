// genmigrate writes golint/migdata.vu: the structs of golangci-lint v2.14.0's
// pkg/commands/internal/migrate (versionone: what `migrate` decodes, versiontwo: what it writes)
// and the conversion functions that only copy fields, read from its sources with go/ast.
//
//	go run ./tools/genmigrate GOLANGCI_LINT_SOURCE > migdata.vu
package main

import (
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"os"
	"path/filepath"
	"reflect"
	"sort"
	"strings"
)

type field struct{ name, key, typ, flag string }

type structs struct {
	tag   string
	order []string
	defs  map[string][]field
	alias map[string]string
}

func typeStr(s *structs, owner string, fname string, e ast.Expr) string {
	switch t := e.(type) {
	case *ast.Ident:
		return t.Name
	case *ast.StarExpr:
		return "*" + typeStr(s, owner, fname, t.X)
	case *ast.ArrayType:
		return "[]" + typeStr(s, owner, fname, t.Elt)
	case *ast.MapType:
		return "map[" + typeStr(s, owner, fname, t.Key) + "]" + typeStr(s, owner, fname, t.Value)
	case *ast.SelectorExpr:
		return t.X.(*ast.Ident).Name + "." + t.Sel.Name
	case *ast.InterfaceType:
		return "any"
	case *ast.StructType:
		name := owner + "_" + fname
		s.addStruct(name, t)
		return name
	}
	panic(fmt.Sprintf("type %T", e))
}

func (s *structs) addStruct(name string, st *ast.StructType) {
	s.order = append(s.order, name)
	var fs []field
	for _, f := range st.Fields.List {
		tag := ""
		if f.Tag != nil {
			tag = reflect.StructTag(strings.Trim(f.Tag.Value, "`")).Get(s.tag)
		}
		parts := strings.Split(tag, ",")
		key, flag := parts[0], ""
		for _, p := range parts[1:] {
			if p == "squash" || p == "inline" {
				flag = "inline"
			}
		}
		if key == "-" {
			flag = "skip"
		}
		if len(f.Names) == 0 {
			tn := typeStr(s, name, "", f.Type)
			fs = append(fs, field{tn, key, tn, "inline"})
			continue
		}
		for _, n := range f.Names {
			if !n.IsExported() {
				continue
			}
			fs = append(fs, field{n.Name, key, typeStr(s, name, n.Name, f.Type), flag})
		}
	}
	s.defs[name] = fs
}

func load(dir, tag string) *structs {
	s := &structs{tag: tag, defs: map[string][]field{}, alias: map[string]string{}}
	files, _ := filepath.Glob(filepath.Join(dir, "*.go"))
	sort.Strings(files)
	for _, f := range files {
		if strings.HasSuffix(f, "_test.go") {
			continue
		}
		af, err := parser.ParseFile(token.NewFileSet(), f, nil, 0)
		if err != nil {
			panic(err)
		}
		for _, d := range af.Decls {
			g, ok := d.(*ast.GenDecl)
			if !ok || g.Tok != token.TYPE {
				continue
			}
			for _, sp := range g.Specs {
				ts := sp.(*ast.TypeSpec)
				if st, ok := ts.Type.(*ast.StructType); ok {
					s.addStruct(ts.Name.Name, st)
				} else {
					s.alias[ts.Name.Name] = typeStr(s, ts.Name.Name, "", ts.Type)
				}
			}
		}
	}
	return s
}

func emit(fn string, s *structs) {
	fmt.Printf("fn %s() -> [Str]:\n  return [", fn)
	first := true
	for _, n := range s.order {
		var b strings.Builder
		b.WriteString(n)
		for _, f := range s.defs[n] {
			fmt.Fprintf(&b, "|%s:%s:%s:%s", f.name, f.key, f.typ, f.flag)
		}
		if !first {
			fmt.Print(", ")
		}
		first = false
		fmt.Printf("%q", b.String())
	}
	var names []string
	for n := range s.alias {
		names = append(names, n)
	}
	sort.Strings(names)
	for _, n := range names {
		fmt.Printf(", %q", "="+n+"|"+s.alias[n])
	}
	fmt.Println("]")
	fmt.Println()
}

// The conversion functions whose body is `return versiontwo.T{F: old.Path, ...}` (or that build the
// value in a variable the same way and return it): "name|V1|V2|F=Path|...". Others are written by hand.
func conversions(dir string) []string {
	var out []string
	files, _ := filepath.Glob(filepath.Join(dir, "migrate_*.go"))
	sort.Strings(files)
	for _, f := range files {
		if strings.HasSuffix(f, "_test.go") {
			continue
		}
		af, err := parser.ParseFile(token.NewFileSet(), f, nil, 0)
		if err != nil {
			panic(err)
		}
		for _, d := range af.Decls {
			fd, ok := d.(*ast.FuncDecl)
			if !ok || len(fd.Body.List) != 1 || fd.Type.Params.NumFields() != 1 || fd.Type.Results.NumFields() != 1 {
				continue
			}
			ret, ok := fd.Body.List[0].(*ast.ReturnStmt)
			if !ok || len(ret.Results) != 1 {
				continue
			}
			cl, ok := ret.Results[0].(*ast.CompositeLit)
			if !ok {
				continue
			}
			sel, ok := cl.Type.(*ast.SelectorExpr)
			if !ok {
				continue
			}
			ptype := fd.Type.Params.List[0].Type
			psel, ok := ptype.(*ast.SelectorExpr)
			if !ok {
				continue
			}
			line := fd.Name.Name + "|" + psel.Sel.Name + "|" + sel.Sel.Name
			simple := true
			for _, el := range cl.Elts {
				kv := el.(*ast.KeyValueExpr)
				path := exprPath(kv.Value)
				if path == "" {
					if id, ok := kv.Value.(*ast.Ident); ok && id.Name == "nil" {
						continue
					}
					if call, ok := kv.Value.(*ast.CallExpr); ok {
						if fn, ok := call.Fun.(*ast.Ident); ok && len(call.Args) == 1 {
							arg := exprPath(call.Args[0])
							if id, ok := call.Args[0].(*ast.Ident); ok && id.Name == "old" {
								arg = "."
							}
							if arg != "" {
								line += "|" + kv.Key.(*ast.Ident).Name + "=" + fn.Name + "(" + arg + ")"
								continue
							}
						}
					}
					if bl, ok := kv.Value.(*ast.BasicLit); ok && bl.Value == "0" {
						continue
					}
					simple = false
					break
				}
				line += "|" + kv.Key.(*ast.Ident).Name + "=" + path
			}
			if simple {
				out = append(out, line)
			}
		}
	}
	return out
}

func exprPath(e ast.Expr) string {
	var parts []string
	for {
		switch x := e.(type) {
		case *ast.SelectorExpr:
			parts = append([]string{x.Sel.Name}, parts...)
			e = x.X
			continue
		case *ast.Ident:
			if x.Name == "old" && len(parts) > 0 {
				return strings.Join(parts, ".")
			}
		}
		return ""
	}
}

// allLinters() of migrate_linter_names.go: "name|presets|slow|default|alternative names".
func linters(dir string) []string {
	af, err := parser.ParseFile(token.NewFileSet(), filepath.Join(dir, "migrate_linter_names.go"), nil, 0)
	if err != nil {
		panic(err)
	}
	var out []string
	for _, d := range af.Decls {
		fd, ok := d.(*ast.FuncDecl)
		if !ok || fd.Name.Name != "allLinters" {
			continue
		}
		cl := fd.Body.List[0].(*ast.ReturnStmt).Results[0].(*ast.CompositeLit)
		for _, el := range cl.Elts {
			vals := map[string]string{}
			for _, e := range el.(*ast.CompositeLit).Elts {
				kv := e.(*ast.KeyValueExpr)
				switch v := kv.Value.(type) {
				case *ast.BasicLit:
					vals[kv.Key.(*ast.Ident).Name] = strings.Trim(v.Value, "\"")
				case *ast.Ident:
					vals[kv.Key.(*ast.Ident).Name] = v.Name
				case *ast.CompositeLit:
					var xs []string
					for _, x := range v.Elts {
						xs = append(xs, strings.Trim(x.(*ast.BasicLit).Value, "\""))
					}
					vals[kv.Key.(*ast.Ident).Name] = strings.Join(xs, ",")
				}
			}
			out = append(out, vals["Name"]+"|"+vals["Presets"]+"|"+vals["Slow"]+"|"+vals["Default"]+"|"+vals["AlternativeNames"])
		}
	}
	return out
}

func main() {
	src := os.Args[1]
	m := filepath.Join(src, "pkg/commands/internal/migrate")
	fmt.Println("# Generated by tools/genmigrate from golangci-lint v2.14.0's pkg/commands/internal/migrate: the")
	fmt.Println("# structs `migrate` decodes (v1: mapstructure keys) and writes (v2: yaml keys), one string per struct")
	fmt.Println("# (\"Name|Field:key:type:flag|...\", flag inline or skip; \"=Name|type\" for named non-struct types), and")
	fmt.Println("# the conversion functions that only copy fields (\"func|V1|V2|Field=Path|Field=func(Path)|...\").")
	fmt.Println()
	emit("v1_types", load(filepath.Join(m, "versionone"), "mapstructure"))
	emit("v2_types", load(filepath.Join(m, "versiontwo"), "yaml"))
	fmt.Print("fn conversions() -> [Str]:\n  return [")
	for i, c := range conversions(m) {
		if i > 0 {
			fmt.Print(", ")
		}
		fmt.Printf("%q", c)
	}
	fmt.Println("]")
	fmt.Println()
	fmt.Print("fn linter_infos() -> [Str]:\n  return [")
	for i, c := range linters(m) {
		if i > 0 {
			fmt.Print(", ")
		}
		fmt.Printf("%q", c)
	}
	fmt.Println("]")
}
