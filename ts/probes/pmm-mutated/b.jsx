import { useMemo, useCallback } from 'react';
import { useHook, mutate, identity } from './lib';

export function OptionalCond(props) {
  const data = useMemo(() => {
    const x = [];
    if (props.cond) {
      x.push(props.a?.b);
    } else {
      x.push(props.a.b);
    }
    return x;
  }, [props.cond, props.a?.b]);
  return <div>{data}</div>;
}

export function OptionalOnly(props) {
  const v = useMemo(() => props.a?.b?.c, [props.a.b.c]);
  return <div>{v}</div>;
}

export function NonOptionalInBody(props) {
  const v = useMemo(() => props.a.b, [props.a?.b]);
  return <div>{v}</div>;
}

export function MixedChain(props) {
  const v = useMemo(() => {
    if (props.x) return props.a?.b.c;
    return props.a.b?.c;
  }, [props.a?.b?.c]);
  return <div>{v}</div>;
}

export function HookInCallbackScope({ a }) {
  const x = identity({ a });
  const h = useHook(x);
  const cb = useCallback(() => [x, h], [x, h]);
  mutate(x);
  return <div onClick={cb} />;
}

export function useLater(a) {
  const arr = [a];
  const first = useCallback(() => arr[0], [arr]);
  useHook();
  arr.push(2);
  return first;
}

export function DestructuredDep({ obj }) {
  const { a, b } = obj;
  const v = useMemo(() => a + b, [a, b]);
  return <div>{v}</div>;
}

export function InnerDestructure({ items }) {
  const v = useMemo(() => {
    const [first, ...rest] = items;
    return { first, rest };
  }, [items]);
  return <div>{v.first}</div>;
}
