#!/usr/bin/env bash
# Deploys the given image with the Helm chart to a throwaway kind cluster and
# runs user flow 1 (register a target, see it come up) through the real API.
# Usage: scripts/ci-kind-smoke.sh <image:tag>
set -euo pipefail

IMAGE=$1
CLUSTER=lf-smoke
NS=smoke
cd "$(dirname "$0")/.."

kind get clusters | grep -qx "$CLUSTER" || kind create cluster --name "$CLUSTER" --wait 120s
kubectl config use-context "kind-$CLUSTER" >/dev/null
kind load docker-image "$IMAGE" --name "$CLUSTER"

kubectl create namespace "$NS" --dry-run=client -o yaml | kubectl apply -f -
kubectl -n "$NS" create secret generic linkfigyelo-db --from-literal=password="smoke-$RANDOM$RANDOM" \
  --dry-run=client -o yaml | kubectl apply -f -

helm upgrade --install lf deploy/chart -n "$NS" -f deploy/envs/dev/values.yaml \
  --set image.repository="${IMAGE%:*}" --set image.tag="${IMAGE##*:}" \
  --set metrics.serviceMonitor=false --set metrics.rules=false \
  --wait --timeout 5m

kubectl -n "$NS" port-forward svc/lf-api 18000:80 >/dev/null 2>&1 &
PF=$!
trap 'kill $PF 2>/dev/null || true' EXIT
for _ in $(seq 30); do curl -sf localhost:18000/readyz >/dev/null && break; sleep 1; done

curl -sf -X POST localhost:18000/targets -H 'content-type: application/json' \
  -d '{"url": "http://lf-api/healthz", "name": "self", "interval_s": 10}'
echo
for _ in $(seq 30); do
  status=$(curl -sf localhost:18000/targets/1 | python3 -c 'import json,sys; print(json.load(sys.stdin)["status"])')
  echo "target status: $status"
  [ "$status" = "up" ] && exit 0
  sleep 2
done
kubectl -n "$NS" logs deploy/lf-worker --tail 50
exit 1
