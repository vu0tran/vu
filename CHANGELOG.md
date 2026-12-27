# Vu changelog

How Vu got where it is, round by round: what each round added, what the attack rounds found, and
the numbers as they were measured at the time. Later rounds sometimes changed earlier numbers, and
notes marked **Later** say so. For an introduction to the language, see [README.md](README.md);
for the language itself, [SPEC.md](SPEC.md).

The first sections (Results through LLM tokens) are the comparison from rounds 1 and 2.



## Extern calls in a loop moved out of its function

`vu build` gave C that didn't compile ("use of undeclared identifier 'vu_inpar'") for a function with a loop like

```
for t in tabs:
  if web(t.url):
    let site = window_name(ffi, t.url)
    names[t.id] = site + ""
    if site not in shown: shown.push(site)
```

The compiler moves such a loop's general version, which seldom runs, into a function of its own. A function that
calls C asks once, at its start, whether it runs inside a par loop, and the function made for the loop didn't
ask. Now it does, and where no par loop can reach it the question is left out, as elsewhere.

Tests: `tests/ffi/116_loop_moved_out`, which the compiler before this can't build, and `117_moved_loop_in_par`: the
same function called from a par loop still stops the program with the message. One round; nothing else found.
