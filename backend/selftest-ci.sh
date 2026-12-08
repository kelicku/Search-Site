#!/usr/bin/env bash
# Runs the packaged Linux binary's self-test on the CI machine and reports results as annotations.
set -u
BIN="${BIN:-./dist/JPStoreDiscovery}"
out="$("$BIN" --self-test "$@" 2>&1)"; code=$?
echo "$out"
esc() { sed -e 's/%/%25/g' | awk 'BEGIN{ORS="%0A"} {print}'; }
results="$(echo "$out" | grep -E '^\[(PASS|FAIL)\]|SELF-TEST')"
title="Self-test (Linux)"; [ "$#" -gt 0 ] && title="Self-test (Linux, with job)"
if [ -n "$results" ]; then
  kind=notice; [ "$code" -ne 0 ] && kind=error
  echo "::$kind title=$title::$(echo "$results" | esc)"
fi
if [ "$code" -ne 0 ]; then
  log="$JPDISC_DATA_DIR/logs/app.log"
  tail_="$( [ -f "$log" ] && tail -n 40 "$log" || echo "$out" | tail -n 40 )"
  echo "::error title=App log (last lines, Linux)::$(echo "$tail_" | esc)"
  exit 1
fi
