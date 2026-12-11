// not a component file at top level: only a nested component
import { useMemo, useCallback } from 'react';
import { useHook } from './lib';

function wrap() {
  return function Inner(props) {
    const x = [props.a];
    useHook();
    x.push(1);
    return useCallback(() => [x], [x]);
  };
}
export { wrap };

export const useArrowHook = (a) => {
  const x = [a];
  useHook();
  x.push(1);
  return useMemo(() => [x], [x]);
};

export default (props) => {
  const x = [props.a];
  useHook();
  x.push(1);
  return useCallback(() => [x], [x]);
};
