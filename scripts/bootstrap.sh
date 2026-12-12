#!/usr/bin/env bash
# Builds the whole local platform from nothing: kind cluster, Argo CD,
# runtime secrets, and the root Argo CD application. Safe to re-run.
set -euo pipefail

CLUSTER=linkfigyelo
ARGOCD_CHART_VERSION=10.20.9
cd "$(dirname "$0")/.."

if ! kind get clusters | grep -qx "$CLUSTER"; then
  kind create cluster --config deploy/kind/cluster.yaml
fi
kubectl config use-context "kind-$CLUSTER" >/dev/null

echo "== Argo CD"
helm repo add argo https://argoproj.github.io/argo-helm >/dev/null 2>&1 || true
helm upgrade --install argocd argo/argo-cd --version "$ARGOCD_CHART_VERSION" \
  --namespace argocd --create-namespace -f deploy/platform/argocd-values.yaml --wait

echo "== Secrets (generated here, never committed)"
random() { head -c 32 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24; }
ensure_secret() { # namespace name key=value...
  local ns=$1 name=$2; shift 2
  kubectl create namespace "$ns" --dry-run=client -o yaml | kubectl apply -f - >/dev/null
  if ! kubectl -n "$ns" get secret "$name" >/dev/null 2>&1; then
    local args=()
    for kv in "$@"; do args+=("--from-literal=$kv"); done
    kubectl -n "$ns" create secret generic "$name" "${args[@]}"
  fi
}
ensure_secret linkfigyelo-dev linkfigyelo-db "password=$(random)"
ensure_secret linkfigyelo-prod linkfigyelo-db "password=$(random)"
ensure_secret monitoring grafana-admin "admin-user=admin" "admin-password=$(random)"

echo "== Root application"
kubectl apply -f deploy/argocd/root.yaml

cat <<EOF

Done. Argo CD now syncs everything else from Git (a few minutes).
  kubectl -n argocd get applications
Argo CD UI:   kubectl -n argocd port-forward svc/argocd-server 8080:80
              password: kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d
Grafana:      kubectl -n monitoring port-forward svc/kps-grafana 3000:80
              password: kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d
API (prod):   kubectl -n linkfigyelo-prod port-forward svc/lf-api 8000:80
EOF
