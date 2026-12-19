export {};
interface N2 { parent?: N2; name: string }
type O = { a?: { b?: { c?: number; name: string } } };
declare const n: N2 | undefined;
declare const o: O | undefined;
const r1 = n && n.parent?.parent && n.parent.parent.name;
const r2 = o && o.a?.b && o.a.b.c;
const r3 = o && o.a?.b && o.a.b.name;
const r4 = n && n.parent?.parent && n.parent.parent.parent;
const r5 = n && n.parent?.parent;
const r6 = o && o.a?.b;
const r7 = n && n.parent?.parent && n.parent?.parent.name;
const r8 = o && o.a?.b && o.a?.b.c;
const r9 = n && n?.parent;
const r10 = o && o.a && o.a?.b && o.a.b.c;
