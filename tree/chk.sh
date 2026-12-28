#!/bin/sh
# Checks every module (vu check wants a main): chk.sh
cd "$(dirname "$0")" && ${VU:-vu} check tree.vu
