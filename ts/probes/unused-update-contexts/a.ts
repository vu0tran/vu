// no-unused-vars: when an update or assignment's value is dropped (each case in a function of its own)
export async function f0(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; n++ === 0; void x; void g; void p; void q; }
export async function f1(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; await (n++ === 0); void x; void g; void p; void q; }
export async function f2(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; await n++; void x; void g; void p; void q; }
export async function f3(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; void n++; void x; void g; void p; void q; }
export async function f4(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; (n++ === 0) ? g() : g(); void x; void g; void p; void q; }
export async function f5(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; g(n++); void x; void g; void p; void q; }
export async function f6(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; (n++, g()); void x; void g; void p; void q; }
export async function f7(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; return (g(), n++); void x; void g; void p; void q; }
export async function f8(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; return await n++; void x; void g; void p; void q; }
export async function f9(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = n++; void x; void g; void p; void q; }
export async function f10(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = (n++, 1); void x; void g; void p; void q; }
export async function f11(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; g(n++ === 0 ? 1 : 2); void x; void g; void p; void q; }
export async function f12(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; n++ === 0 && g(); void x; void g; void p; void q; }
export async function f13(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; g() && n++; void x; void g; void p; void q; }
export async function f14(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; !n++; void x; void g; void p; void q; }
export async function f15(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; typeof n++; void x; void g; void p; void q; }
export async function f16(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; [n++]; void x; void g; void p; void q; }
export async function f17(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; ({a: n++}); void x; void g; void p; void q; }
export async function f18(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; `${n++}`; void x; void g; void p; void q; }
export async function f19(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; await (n++ === 0 ? p : p); void x; void g; void p; void q; }
export async function f21(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; throw n++; void x; void g; void p; void q; }
export async function f22(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (;; n++) break; void x; void g; void p; void q; }
export async function f23(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; while (n++ < 3) {} void x; void g; void p; void q; }
export async function f24(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; q[n++]; void x; void g; void p; void q; }
export async function f25(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; n++ + 1; void x; void g; void p; void q; }
export async function f26(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; const c = () => n++; void x; void g; void p; void q; }
export async function f27(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; const c = () => { n++ === 0; }; void x; void g; void p; void q; }
export async function f28(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; g(() => (n++, 1)); void x; void g; void p; void q; }
export async function f29(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; return n++ === 0 ? p : q; void x; void g; void p; void q; }
export async function f30(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; return (n++ === 0, p); void x; void g; void p; void q; }
export async function f31(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x ||= n++; void x; void g; void p; void q; }
export async function f32(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = x ? n++ : 0; void x; void g; void p; void q; }
export async function f33(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; (n++ as number); void x; void g; void p; void q; }
export async function f34(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; g()?.[n++]; void x; void g; void p; void q; }
export async function f35(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; switch (n++) {} void x; void g; void p; void q; }
export async function f36(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (const v of [n++]) void v; void x; void g; void p; void q; }
export async function f37(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (const k in [n++]) void k; void x; void g; void p; void q; }
export async function f38(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = (n++, g(), 2); void x; void g; void p; void q; }
export async function f39(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = (g(), n++); void x; void g; void p; void q; }
export async function f40(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; if ((n++, true)) {} void x; void g; void p; void q; }
export async function f41(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = (n++ as number); void x; void g; void p; void q; }
export async function f42(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; void (n = n + 1); void x; void g; void p; void q; }
export async function f43(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; !(n += 1); void x; void g; void p; void q; }
export async function f44(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; q[n += 1]; void x; void g; void p; void q; }
export async function f45(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = (n += 1, 2); void x; void g; void p; void q; }
export async function f46(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; (n = n + 1) === 0; void x; void g; void p; void q; }
export async function f47(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; q[n++] = 1; void x; void g; void p; void q; }
export async function f48(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = q[n++] = 1; void x; void g; void p; void q; }
export async function f49(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; ({[n++]: 1}); void x; void g; void p; void q; }
export async function f50(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; delete q[n++]; void x; void g; void p; void q; }
export async function f51(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; [...[n++]]; void x; void g; void p; void q; }
export async function f52(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; ({...[n++]}); void x; void g; void p; void q; }
export async function f53(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = [n++]; void x; void g; void p; void q; }
export async function f54(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; g({ [n++]: 1 }); void x; void g; void p; void q; }
export async function f55(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (let i = 0; i < 3; i++, n++) {} void x; void g; void p; void q; }
export async function f56(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (n++; ;) break; void x; void g; void p; void q; }
export async function f57(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; n++ satisfies number; void x; void g; void p; void q; }
export async function f58(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; x = `${n++}`; void x; void g; void p; void q; }
export async function f59(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; q[(n++, 0)] = 1; void x; void g; void p; void q; }
export async function f60(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; g(n++, n++); void x; void g; void p; void q; }
export async function f61(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (let i = 0; i < 3; n++) {} void x; void g; void p; void q; }
export async function f62(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; while (g()) { n++; } void x; void g; void p; void q; }
export async function f63(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (const v of q) { n++; void v; } void x; void g; void p; void q; }
export async function f64(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (n++, n++; ;) break; void x; void g; void p; void q; }
export async function f65(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (x of [n++]) {} void x; void g; void p; void q; }
export async function f66(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (x in [n++]) {} void x; void g; void p; void q; }
export async function f67(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; do { n++; } while (g()); void x; void g; void p; void q; }
export async function f68(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; while (g()) { x = n++; } void x; void g; void p; void q; }
export async function f69(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (const v of q) n += v; void x; void g; void p; void q; }
export async function f70(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (;;) { n++; if (g()) break; } void x; void g; void p; void q; }
export async function f71(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (n = 1; ;) break; void x; void g; void p; void q; }
export async function f72(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (n = n + 1; ;) break; void x; void g; void p; void q; }
export async function f73(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; for (let i = n++; i < 2; i++) {} void x; void g; void p; void q; }
export async function f74(g: () => unknown, p: Promise<void>, q: number[]) { let n = 0; let x: unknown = 0; while (g()) n++ === 0; void x; void g; void p; void q; }

// a used rest parameter doesn't excuse the parameters before it
export function r1(fn: number, ...args: number[]) { return args; }
export function r2(a: number, b: number, ...r: number[]) { return b + r.length; }
export function r3(a: number, b: number, ...r: number[]) { return r; }
export function r4(a: number, ...[x]: number[]) { return x; }
export function r5(a: number, ...r: number[]) { return a; }
export class C { m(a: number, ...r: number[]) { return r; } }
export const r6 = (fn: number, ...args: number[]) => args;

let d = 0;
export default d++;
