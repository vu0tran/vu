import * as React from 'react';
import { useMemo, useCallback, useState } from 'react';
import { useHook, mutate, compute, makeObj } from './lib';

export function LoopMemo({ rows }: { rows: number[][] }) {
  const acc: number[] = [];
  for (let i = 0; i < rows.length; i++) {
    for (const v of rows[i]) acc.push(v);
  }
  const sum = useMemo(() => acc.reduce((a, b) => a + b, 0), [acc]);
  acc.push(sum);
  return <div>{sum}</div>;
}

export function SwitchMemo({ kind, a, b }: { kind: string; a: number; b: number }) {
  const v = useMemo(() => {
    switch (kind) {
      case 'a':
        return a;
      case 'b':
        return b;
      default:
        return 0;
    }
  }, [kind, a, b]);
  return <div>{v}</div>;
}

export function ComputedKey({ map, key }: { map: Record<string, number>; key: string }) {
  const v = useMemo(() => map[key] * 2, [map, key]);
  const w = useMemo(() => map[key], [map[key]]);
  return <div>{v + w}</div>;
}

export function IndexDep({ list }: { list: number[] }) {
  const v = useMemo(() => list[0] + 1, [list[0]]);
  return <div>{v}</div>;
}

export function DepsVariable({ a }: { a: number }) {
  const deps = [a];
  const v = useMemo(() => a + 1, deps);
  return <div>{v}</div>;
}

export function NonInline({ a }: { a: number }) {
  const fn = () => a * 2;
  const v = useMemo(fn, [a]);
  return <div>{v}</div>;
}

export function AsyncCb({ load }: { load: () => Promise<number> }) {
  const [n, setN] = useState(0);
  const go = useCallback(async () => {
    const r = await load();
    setN(r + n);
  }, [load, n]);
  return <button onClick={go}>{n}</button>;
}

export function Namespaced({ a }: { a: number[] }) {
  const v = React.useMemo(() => a.slice(), [a]);
  mutate(v);
  const w = React.useCallback(() => v, [v]);
  return <div onClick={w} />;
}

export function ManyMemos({ a, b, c }: { a: number; b: number; c: number }) {
  const x = useMemo(() => makeObj(a), [a]);
  const y = useMemo(() => makeObj(b), [b]);
  const z = useMemo(() => compute(x, y, c), [x, y, c]);
  useHook(z);
  const w = useMemo(() => ({ z }), [z]);
  mutate(x);
  return <div>{String(w)}</div>;
}

export function TernaryDeps({ a, b, flag }: { a: number; b: number; flag: boolean }) {
  const v = useMemo(() => (flag ? a : b), [flag, a, b]);
  const w = useMemo(() => (flag && a) || b, [flag, a, b]);
  return <div>{v + w}</div>;
}

export function Factory() {
  function Inner({ q }: { q: number }) {
    const v = useMemo(() => [q], [q]);
    return <div>{v}</div>;
  }
  return <Inner q={1} />;
}

export function NullishDeps({ o }: { o?: { p?: number } }) {
  const v = useMemo(() => o?.p ?? 0, [o?.p]);
  return <div>{v}</div>;
}
