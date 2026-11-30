# Python model of tests/targeted/1105_chase_owned_temps.vu (its expected output)
tag = {i: f"t{i % 10}x" for i in range(300)}
keys = [(i * 37) % 400 for i in range(2000)]
t_of = lambda k: tag.get(k, "none")
i_of = lambda k: (k * 3, tag[k]) if k in tag else (-1, "-")
none = sum(1 for k in keys if t_of(k) == "none")
lens = sum(len(t_of(k)) for k in keys)
def tmod(a, b):
    r = abs(a) % abs(b)
    return -r if a < 0 else r
sa = sum(tmod(i_of(k)[0], 7) for k in keys)
names = sum(len(i_of(k)[1]) for k in keys)
text = "".join(f"{t_of(k)};" for k in keys if k == 7)
wsum = sum(i_of(k)[0] for k in keys)
wl = sum(len(i_of(k)[1]) for k in keys)
print(f"{none + 800} {len(keys)} | {lens} {int(sa / 20)} | {len(text) + 9} {names // 3} | {wsum} {wl}")
