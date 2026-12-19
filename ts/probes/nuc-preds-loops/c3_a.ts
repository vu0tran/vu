export {};
declare const arr: string[];
declare const tup: [number, string];
declare const ro: readonly number[];
declare const ua: string[] | number[];
declare const s: string;
arr.filter(x => true);
arr.filter(x => false);
arr.filter(x => x);
arr.filter(x => 1);
arr.filter(x => { return true; });
arr.filter(x => { return {}; });
arr.filter(x => { if (x) return true; return true; });
arr.filter(function (x) { return null; });
arr.find(() => undefined);
arr.some(() => "a");
arr.every(() => 0);
arr.findIndex(() => []);
arr.findLast(() => true);
arr.findLastIndex(() => false);
arr.map(() => true);
tup.filter(() => true);
ro.filter(() => true);
ua.filter(() => true);
arr["filter"](() => true);
const t1 = () => true;
arr.filter(t1);
declare function fb(x: string): boolean;
arr.filter(fb);
declare function ft(x: string): true;
arr.filter(ft);
declare function fo(x: string): object;
arr.filter(fo);
declare function fov(x: string): object;
declare function fov(x: string, y: number): undefined;
arr.filter(fov);
arr.filter(Boolean);
arr.filter((x): x is string => true);
arr.filter(async () => true);
arr.filter(() => s);
arr.filter(() => void 0);
declare const anyf: any;
arr.filter(anyf);
function gg<T>(x: T) { arr.filter(() => x); }
arr?.filter(() => true);
arr.filter?.(() => true);
const not = { filter(cb: () => boolean) { return cb; } };
not.filter(() => true);
arr.filter(() => true, 1);
arr.filter();
arr.filter((x) => x.length > 0 ? true : true);
while (true) { break; }
while (false) {}
while (1) { break; }
while (0) {}
while ("a") { break; }
do {} while (true);
for (; true; ) { break; }
for (; 1; ) { break; }
declare const tt: true;
while (tt) { break; }
while (!0) { break; }
