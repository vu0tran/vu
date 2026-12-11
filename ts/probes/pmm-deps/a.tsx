import { useMemo, useCallback, useState, useRef, useEffect } from 'react';

export function MutatedLater({ items }: { items: string[] }) {
  const list = [];
  for (const i of items) list.push(i);
  const sorted = useMemo(() => [...list].sort(), [list]);
  list.push('x');
  return <div>{sorted.join(',')}</div>;
}

export function HookInside({ a }: { a: number }) {
  const x = { a };
  const cb = useCallback(() => {
    return x.a;
  }, [x]);
  useEffect(() => {}, []);
  return <button onClick={cb}>{a}</button>;
}

export function LessSpecific(props: { a: { b: number; c: number } }) {
  const v = useMemo(() => props.a.b + props.a.c, [props.a.b]);
  return <span>{v}</span>;
}

export function MoreSpecific(props: { a: { b: number } }) {
  const v = useMemo(() => ({ x: props.a }), [props.a.b]);
  return <span>{v.x.b}</span>;
}

export function NoDeps({ a }: { a: number }) {
  const v = useMemo(() => [a]);
  return <div>{v}</div>;
}

export function StateSetter() {
  const [s, setS] = useState(0);
  const inc = useCallback(() => setS(s + 1), [s]);
  const obj = useMemo(() => ({ s }), [s]);
  setS(obj.s);
  return <button onClick={inc}>{obj.s}</button>;
}

export function EarlyReturn({ a, b }: { a?: number[]; b: number }) {
  const v = useMemo(() => {
    if (!a) return null;
    return a.map((x) => x + b);
  }, [a, b]);
  return <div>{v}</div>;
}

export function OptionalDeps({ user }: { user?: { profile?: { name: string } } }) {
  const name = useMemo(() => user?.profile?.name.toUpperCase(), [user?.profile]);
  return <div>{name}</div>;
}

