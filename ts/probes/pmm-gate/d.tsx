import { memo, forwardRef, useMemo, useCallback, useImperativeHandle } from 'react';
import { useHook, mutate } from './lib';

export default memo(function Card({ a }: { a: number[] }) {
  const x = useMemo(() => a.slice(), [a]);
  useHook();
  mutate(x);
  const cb = useCallback(() => x, [x]);
  return <div onClick={cb} />;
});

export const Fwd = forwardRef<HTMLDivElement, { a: number[] }>(function Fwd({ a }, ref) {
  const list = [...a];
  useImperativeHandle(ref, () => ({ list }) as never);
  list.push(1);
  const v = useMemo(() => list.length, [list]);
  return <div>{v}</div>;
});

export function Suppressed({ a }: { a: number[] }) {
  const x = [a];
  useHook();
  x.push(1);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const v = useMemo(() => [x], []);
  return <div>{v}</div>;
}

export function NoMemo({ a }: { a: number[] }) {
  'use no memo';
  const x = [a];
  useHook();
  x.push(1);
  const v = useCallback(() => [x], [x]);
  return <div onClick={v} />;
}

const helpers = {
  Thing({ a }: { a: number[] }) {
    const x = [a];
    useHook();
    x.push(1);
    return useCallback(() => [x], [x]);
  },
};
export { helpers };

export function useMulti(props: { a: number; b: number[] }) {
  const one = [props.a];
  useHook();
  one.push(2);
  const two = props.b.slice();
  const f = useCallback(() => one, [one]);
  const g = useMemo(() => two.concat(one), [two, one]);
  mutate(two);
  return [f, g];
}
