import { useMemo, useCallback, useState, useRef } from 'react';
import { useHook, mutate, identity, Stack } from './lib';

export function PropsSpread(props: { a: number[]; b: string }) {
  const { a, ...rest } = props;
  const v = useMemo(() => ({ ...rest, n: a.length }), [rest, a]);
  mutate(rest);
  return <div>{String(v)}</div>;
}

export function Jsx({ items }: { items: string[] }) {
  const el = <Stack items={items} />;
  const wrapped = useMemo(() => <div>{el}</div>, [el]);
  return wrapped;
}

export function TwoMutated({ a }: { a: number }) {
  const p = [a];
  const q = [a];
  useHook();
  p.push(1);
  q.push(2);
  const v = useMemo(() => [p, q], [p, q]);
  return <div>{v.length}</div>;
}

export function RefInDeps() {
  const ref = useRef<number[]>([]);
  const add = useCallback((n: number) => ref.current.push(n), [ref]);
  return <div onClick={() => add(1)} />;
}

export function StateFn() {
  const [items, setItems] = useState<number[]>([]);
  const push = useCallback((n: number) => setItems((xs) => [...xs, n]), []);
  const total = useMemo(() => items.reduce((a, b) => a + b, 0), [items]);
  return <div onClick={() => push(total)}>{total}</div>;
}

export function IdentityThenMutate({ a }: { a: { n: number } }) {
  const b = identity(a);
  const v = useMemo(() => b.n, [b]);
  mutate(b);
  return <div>{v}</div>;
}

export function NestedMemoInCallback({ a }: { a: number[] }) {
  const cb = useCallback(() => {
    const inner = a.map((x) => x * 2);
    inner.push(0);
    return inner;
  }, [a]);
  return <div onClick={cb} />;
}

export function useOptionalCall(api?: { get(): number }) {
  const v = useMemo(() => api?.get(), [api]);
  return v;
}

export function LetBinding({ a, b }: { a: number; b: number }) {
  let v;
  v = useMemo(() => a + b, [a, b]);
  return <div>{v}</div>;
}

export function MemoInJsx({ a }: { a: number }) {
  return <div>{useMemo(() => a * 2, [a])}</div>;
}

export function ForOfDeps({ rows }: { rows: { id: number }[] }) {
  const ids: number[] = [];
  for (const r of rows) ids.push(r.id);
  useHook();
  const s = useMemo(() => new Set(ids), [ids]);
  return <div>{s.size}</div>;
}
