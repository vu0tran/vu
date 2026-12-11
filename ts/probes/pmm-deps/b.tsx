import { useMemo, useCallback, useState } from 'react';
import { compute, useData, format } from './lib';

export function Reassigned({ flag, a, b }: { flag: boolean; a: number[]; b: number[] }) {
  let src = a;
  if (flag) src = b;
  const total = useMemo(() => src.reduce((x, y) => x + y, 0), [src]);
  return <div>{total}</div>;
}

export function useCustom(id: string) {
  const data = useData(id);
  const formatted = useMemo(() => format(data), [data]);
  const again = useCallback(() => compute(formatted, id), [formatted, id]);
  return [formatted, again] as const;
}

export function JsxInMemo({ items }: { items: { id: string; label: string }[] }) {
  const rows = useMemo(
    () => items.map((i) => <li key={i.id}>{i.label}</li>),
    [items],
  );
  return <ul>{rows}</ul>;
}

export function TryInMemo({ text }: { text: string }) {
  const parsed = useMemo(() => {
    try {
      return JSON.parse(text);
    } catch {
      return null;
    }
  }, [text]);
  return <pre>{String(parsed)}</pre>;
}

export function ExtraDep({ a, b }: { a: number; b: number }) {
  const v = useMemo(() => a * 2, [a, b]);
  return <div>{v}</div>;
}

export function MissingDep({ a, b }: { a: number; b: number }) {
  const v = useMemo(() => a * b, [a]);
  return <div>{v}</div>;
}

export function ObjectDep({ cfg }: { cfg: { x: number } }) {
  const opts = { ...cfg, y: 1 };
  const v = useMemo(() => compute(opts), [opts]);
  return <div>{v}</div>;
}

export function Chained({ list }: { list: number[] }) {
  const a = useMemo(() => list.filter((x) => x > 0), [list]);
  const b = useMemo(() => a.map((x) => x * 2), [a]);
  const c = useCallback(() => b.length, [b]);
  return <div onClick={c}>{b.length}</div>;
}

export function MutateInside({ list }: { list: number[] }) {
  const out = useMemo(() => {
    const r: number[] = [];
    for (const x of list) r.push(x);
    return r;
  }, [list]);
  out.push(1);
  return <div>{out.length}</div>;
}

export function StateObj() {
  const [state, setState] = useState({ n: 0 });
  const next = useMemo(() => ({ n: state.n + 1 }), [state.n]);
  const go = useCallback(() => setState(next), [next]);
  return <button onClick={go}>{state.n}</button>;
}
