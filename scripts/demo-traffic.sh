#!/usr/bin/env bash
# Demo load for the dashboards: registers a few targets in one environment and
# keeps reading them through the API. Usage: scripts/demo-traffic.sh <namespace> <local-port>
set -uo pipefail

NS=$1
PORT=$2
API=http://localhost:$PORT

kubectl -n "$NS" port-forward svc/lf-api "$PORT":80 >/dev/null 2>&1 &
PF=$!
trap 'kill $PF 2>/dev/null' EXIT
sleep 3

# A target we can switch off to show the outage flow.
kubectl create namespace demo --dry-run=client -o yaml | kubectl apply -f - >/dev/null
kubectl -n demo get deploy demo-target >/dev/null 2>&1 ||
  { kubectl -n demo create deployment demo-target --image=nginx:1.29-alpine --port=80 &&
    kubectl -n demo expose deployment demo-target --port=80; } >/dev/null

for url in https://example.com/ https://www.wikipedia.org/ https://github.com/ \
           http://demo-target.demo.svc/ http://demo-target.demo.svc/missing-page; do
  curl -s -o /dev/null -X POST "$API/targets" -H 'content-type: application/json' \
       -d "{\"url\": \"$url\", \"interval_s\": 15}"
done

while true; do
  if ! curl -s -o /dev/null "$API/readyz"; then   # port-forward lost (pod restart)
    kill $PF 2>/dev/null
    kubectl -n "$NS" port-forward svc/lf-api "$PORT":80 >/dev/null 2>&1 &
    PF=$!
    sleep 3
  fi
  curl -s -o /dev/null "$API/targets"
  for id in 1 2 3 4 5; do curl -s -o /dev/null "$API/targets/$id"; done
  curl -s -o /dev/null "$API/targets/1/checks?limit=20"
  curl -s -o /dev/null "$API/targets/999"            # 404, does not count against the SLO
  sleep 1
done
