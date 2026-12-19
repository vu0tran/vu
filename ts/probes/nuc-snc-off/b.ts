export {};
declare const s: string;
declare const o: { a: 1 };
if (o) {}
if ("x") {}
const a = s ?? 1;
const b = o?.a;
const c = 1 === 1;
const d = s === undefined;
while (true) { break; }
