export function f5<T, K extends keyof T>(x: Pick<T, K> | (() => void)) {
  if (typeof x === "function") x();
}
