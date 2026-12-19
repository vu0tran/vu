export type PathKeys<T> = T extends object ? { [K in keyof T & string]: K | `${K}.${PathKeys<T[K]>}` }[keyof T & string] : never;
export function get<T, P extends PathKeys<T>>(obj: T, path: P): number {
  return path.split(".").length;
}
