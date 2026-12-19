const A = 1;
export enum M1 { X = A, Y = "y" }
export enum M2 { X = 1, Y = X | 2 }
export enum M3 { X = "a", Y = M3.X }
export enum M4 { X = 1, Y = M2.Y, Z = "z" }
