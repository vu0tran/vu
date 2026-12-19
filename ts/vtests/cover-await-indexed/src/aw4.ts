interface P2 { a: Promise<number>; b: string }
export async function c4<K extends keyof P2>(v: P2[K]) {
  const x = await v;
  const n: boolean = x;
  return v;
}
