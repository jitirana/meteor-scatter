#!/bin/sh
# Host test of the beacon sketch (no Arduino needed): g++ with stub headers.
set -e
cd "$(dirname "$0")"
OUT="${TMPDIR:-/tmp}/pu7now_host_test"
g++ -std=c++11 -Wall -Wextra -Wno-unused-parameter -Istubs -o "$OUT" host_test.cpp
"$OUT"
