# A TOML 1.0 decoder, written before it was run

`toml.vu` reads TOML from standard input and prints its values with their types as JSON, the form
[toml-test](https://github.com/toml-lang/toml-test) asks of a decoder.

It was written by Claude on 27 December 2026 under one rule: until the program was finished, the only
command allowed was `vu check`. It took four checks. The first three stopped at an if expression (0.4.0 has
none), a `\u` escape in a string, and errors that weren't passed on. Then it was built once and run
once: 717 of 717 of toml-test's cases for TOML 1.0, 208 valid documents and 509 that must be refused.

```sh
git clone https://github.com/toml-lang/toml-test
vu build toml.vu -o toml && python3 score.py toml-test
```

`score.py` compares numbers and times by value, not by spelling.
