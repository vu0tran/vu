import React, { useMemo, useCallback } from 'react';

export default function Page({ rows, onSelect, filter }) {
  const visible = React.useMemo(() => rows.filter(filter), [rows, filter]);
  const select = React.useCallback((id) => onSelect(id, visible), [onSelect, visible]);
  const counts = useMemo(() => {
    const m = new Map();
    for (const r of visible) m.set(r.kind, (m.get(r.kind) || 0) + 1);
    return m;
  }, [visible]);
  counts.set('all', visible.length);
  return <Table rows={visible} onSelect={select} counts={counts} />;
}

export const Arrow = ({ a }) => {
  const x = useMemo(() => ({ a }), [a]);
  x.b = 2;
  return <div>{x.a}</div>;
};

export function Hoisted({ a }) {
  const cb = useCallback(() => helper(a), [a]);
  function helper(v) {
    return v + 1;
  }
  return <div onClick={cb} />;
}

export function Nested({ a, b }) {
  const outer = useMemo(() => {
    const inner = () => a + b;
    return inner;
  }, [a, b]);
  return <div onClick={outer} />;
}

export function Conditional({ a, cond }) {
  if (cond) {
    return null;
  }
  const v = useMemo(() => [a], [a]);
  return <div>{v}</div>;
}

export function Loop({ items }) {
  const all = [];
  for (const it of items) {
    all.push(it);
  }
  const memo = useMemo(() => all.length, [all]);
  return <div>{memo}</div>;
}

export function SelfRef({ n }) {
  const f = useCallback(function rec(k) {
    return k <= 0 ? 0 : rec(k - 1) + n;
  }, [n]);
  return <div onClick={() => f(3)} />;
}
