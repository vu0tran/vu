#!/bin/bash
# Test images, made with the vips CLI: data/big.jpg (4000x3000) and data/img0..199.jpg (1600x1200)
set -e
d=${1:-data}; mkdir -p "$d/out"
vips gaussnoise "$d/n.v" 4000 3000 --mean 128 --sigma 40
vips bandjoin "$d/n.v $d/n.v $d/n.v" "$d/rgb.v"
vips cast "$d/rgb.v" "$d/u.v" uchar
vips copy "$d/u.v" "$d/big.jpg[Q=90]"
vips crop "$d/u.v" "$d/s.v" 0 0 1600 1200
for i in $(seq 0 199); do vips copy "$d/s.v" "$d/img$i.jpg[Q=85]"; done
rm -f "$d"/*.v
