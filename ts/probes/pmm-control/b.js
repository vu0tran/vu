import { useMemo, useCallback, useEffect, useReducer } from 'react';
import { useHook, mutate, sideEffect } from './lib';

export function useReducerMemo(init) {
  const [state, dispatch] = useReducer((s, a) => s + a, init);
  const add = useCallback((n) => dispatch(n), []);
  const doubled = useMemo(() => state * 2, [state]);
  return { add, doubled };
}

export function useEffectAfter(a) {
  const obj = { a };
  const v = useMemo(() => obj.a, [obj]);
  useEffect(() => {
    obj.b = 1;
  });
  return v;
}

export function useLabel(items) {
  const found = useMemo(() => {
    outer: for (const i of items) {
      for (const j of i) {
        if (j) break outer;
      }
    }
    return items.length;
  }, [items]);
  return found;
}

export function useFinally(x) {
  const v = useMemo(() => {
    try {
      return sideEffect(x);
    } finally {
      mutate(x);
    }
  }, [x]);
  return v;
}

export function useWhile(n) {
  const out = useMemo(() => {
    const r = [];
    let i = 0;
    while (i < n) {
      r.push(i);
      i++;
    }
    return r;
  }, [n]);
  out.push(-1);
  return out;
}

export function useDoWhile(n) {
  const arr = [];
  let i = 0;
  do {
    arr.push(i);
    i++;
  } while (i < n);
  const v = useCallback(() => arr, [arr]);
  useHook();
  return v;
}

export function useConditionalMutation(a, flag) {
  const x = [a];
  if (flag) mutate(x);
  const v = useMemo(() => x.length, [x]);
  return v;
}

export function useClosureMutation(a) {
  const x = [a];
  const fn = () => mutate(x);
  const v = useMemo(() => x[0], [x]);
  fn();
  return v;
}

export function useNoArgs() {
  const v = useMemo(() => Date.now(), []);
  const w = useCallback(() => v, [v]);
  return w;
}
