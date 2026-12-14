#!/bin/sh
# Host test of the beacon sketch (no Arduino needed): g++ with stub headers,
# once per time source (0 = none, 1 = DS3231, 2 = GPS).
set -e
cd "$(dirname "$0")"
for ts in 0 1 2; do
  OUT="${TMPDIR:-/tmp}/pu7now_host_test_$ts"
  g++ -std=c++11 -Wall -Wextra -Wno-unused-parameter -Istubs -DTIME_SOURCE=$ts -o "$OUT" host_test.cpp
  "$OUT"
done
echo "all tests passed"
