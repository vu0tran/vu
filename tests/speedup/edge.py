class BadWord(Exception):
    pass


def sort_in_place(xs: list[int]) -> int:
    xs.sort()
    return len(xs)


def wrong_hint(n: int) -> int:
    return n / 2


def strict_word(w: str) -> int:
    if not w:
        raise BadWord("empty")
    return len(w)


def count_chars(s: str) -> int:
    return len(s)



def total(xs: list[int]) -> int:
    t = 0
    for x in xs:
        t += x * x
    return t



def power(base: int, n: int) -> int:
    """For a huge n Python works on this for ever, inside one operation that no signal stops."""
    return base ** n if n >= 0 else 0


def middle(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def names(n: int, pair: tuple[int, str]) -> int:
    return n
