import { useMemo, useCallback, useState, useContext, useRef } from 'react';
import { arrayPush, makeArray, useHook, Ctx, track } from './lib';

export function useOverlap(a: number, b: number) {
  const x: number[] = [];
  const y: number[] = [];
  arrayPush(x, b);
  const result = useMemo(() => [Math.max(x[1], a)], [a, x]);
  arrayPush(y, 3);
  return { result, y };
}

export function useInvalidating(props: object) {
  const x: object[] = [];
  useHook();
  x.push(props);
  return useCallback(() => [x], [x]);
}

export function Reassigned(props: object) {
  let x: unknown[] = [];
  x.push(props);
  const cb = useCallback(() => [x], [x]);
  x = makeArray();
  return <div onClick={cb} />;
}

export function MemoHookBetween({ a }: { a: number }) {
  const obj = { a };
  const ctx = useContext(Ctx);
  const v = useMemo(() => ({ obj, ctx }), [obj, ctx]);
  return <div>{String(v)}</div>;
}

export function MutateAfterHook({ id }: { id: string }) {
  const list: string[] = [];
  const [n] = useState(0);
  list.push(id);
  const joined = useMemo(() => list.join(n.toString()), [list, n]);
  return <div>{joined}</div>;
}

export function ReassignInside({ a }: { a: number }) {
  let count = 0;
  const inc = useCallback(() => {
    count = count + a;
    return count;
  }, [a]);
  return <button onClick={inc}>{count}</button>;
}

export function CapturesRef({ a }: { a: number }) {
  const r = useRef(a);
  const get = useCallback(() => r.current + a, [a]);
  return <div onClick={get} />;
}

export function TrackMutation({ items }: { items: string[] }) {
  const copy = items.slice();
  const v = useMemo(() => copy.length, [copy]);
  track(copy);
  return <div>{v}</div>;
}

export function MemoOfMemo({ a }: { a: number[] }) {
  const first = useMemo(() => a.slice(), [a]);
  first.push(1);
  const second = useMemo(() => first.length, [first]);
  return <div>{second}</div>;
}
