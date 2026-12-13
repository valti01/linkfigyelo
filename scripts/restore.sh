#!/usr/bin/env bash
# Restores the database of one environment from a backup made by the
# backup CronJob. Usage: scripts/restore.sh <namespace> [dump-file-name]
# Without a file name the newest dump is used.
set -euo pipefail
# Git Bash on Windows would rewrite "/backups/..." into a Windows path.
export MSYS_NO_PATHCONV=1

NS=$1
FILE=${2:-}
REL=lf

PG_POD=$(kubectl -n "$NS" get pod -l app.kubernetes.io/component=postgres -o jsonpath='{.items[0].metadata.name}')

# A short-lived pod mounts the backup volume and streams the dump.
kubectl -n "$NS" delete pod restore-reader --ignore-not-found >/dev/null
kubectl -n "$NS" run restore-reader --image=busybox:1.37 --restart=Never \
  --overrides='{"spec":{"volumes":[{"name":"b","persistentVolumeClaim":{"claimName":"'"$REL"'-backups"}}],
  "containers":[{"name":"restore-reader","image":"busybox:1.37","command":["sleep","600"],
  "volumeMounts":[{"name":"b","mountPath":"/backups"}]}]}}' >/dev/null
kubectl -n "$NS" wait --for=condition=Ready pod/restore-reader --timeout=90s >/dev/null
trap 'kubectl -n "$NS" delete pod restore-reader --ignore-not-found --wait=false >/dev/null' EXIT

if [ -z "$FILE" ]; then
  FILE=$(kubectl -n "$NS" exec restore-reader -- sh -c 'ls -1t /backups/*.dump | head -1 | xargs basename')
fi
echo "restoring $NS from $FILE"

replicas_api=$(kubectl -n "$NS" get deploy "$REL-api" -o jsonpath='{.spec.replicas}')
replicas_worker=$(kubectl -n "$NS" get deploy "$REL-worker" -o jsonpath='{.spec.replicas}')
# Argo CD self-heal would scale the app back up during the restore. The root
# app would also put back the child's sync policy from Git, so pause both.
APP="linkfigyelo-${NS#linkfigyelo-}"
set_autosync() { # app on|off
  local p='{"spec":{"syncPolicy":{"automated":null}}}'
  [ "$2" = on ] && p='{"spec":{"syncPolicy":{"automated":{"prune":true,"selfHeal":true}}}}'
  kubectl -n argocd patch application "$1" --type merge -p "$p" >/dev/null
}
set_autosync root off
set_autosync "$APP" off
trap 'kubectl -n "$NS" delete pod restore-reader --ignore-not-found --wait=false >/dev/null; set_autosync "$APP" on; set_autosync root on' EXIT
kubectl -n "$NS" scale deploy "$REL-api" "$REL-worker" --replicas=0
kubectl -n "$NS" wait --for=delete pod -l 'app.kubernetes.io/component in (api,worker)' --timeout=90s || true

kubectl -n "$NS" exec restore-reader -- cat "/backups/$FILE" |
  kubectl -n "$NS" exec -i "$PG_POD" -- pg_restore -U linkfigyelo -d linkfigyelo --clean --if-exists --no-owner

kubectl -n "$NS" scale deploy "$REL-api" --replicas="$replicas_api"
kubectl -n "$NS" scale deploy "$REL-worker" --replicas="$replicas_worker"
kubectl -n "$NS" rollout status deploy "$REL-api" --timeout=120s
echo "restore finished"
