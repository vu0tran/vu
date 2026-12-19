interface Api { getUser: { result: { name: string } }; list: { result: number[] } }
export async function call<K extends keyof Api>(k: K): Promise<Api[K]["result"]> {
  const r = await fetch(`/${k}`);
  return (await r.json()) as Api[K]["result"];
}
export async function c2<K extends keyof Api>(v: Api[K]["result"]) {
  const x = await v;
  const n: string = x;
  return v;
}
export async function c3<T, K extends keyof T>(v: T[K]) {
  const x = await v;
  const n: string = x;
  return x;
}
export async function c5<K extends keyof Api>(v: Api[K]): Promise<Api[K]> { return v; }
export async function c6<K extends keyof Api>(v: Api[K]): Promise<Api[K]> { return v; }
export const r6 = c6<"list">([1]);
