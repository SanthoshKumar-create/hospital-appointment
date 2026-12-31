#!/usr/bin/env bash
set -euo pipefail
# Do not enable shell tracing while database secrets are in the environment.
: "${DB_PASSWORD:?DB_PASSWORD credential missing}"
: "${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD credential missing}"
: "${FRONTEND_IMAGE:?FRONTEND_IMAGE missing}"
: "${BACKEND_IMAGE:?BACKEND_IMAGE missing}"

kubectl apply -f kubernetes/namespace.yaml

# On later builds, reject changed credentials: MySQL does not reinitialize
# users/passwords when an existing persistent volume is reused.
if [[ -n "$(kubectl -n hospital get secret hospital-db --ignore-not-found -o name)" ]]; then
  kubectl -n hospital get secret hospital-db -o json | python3 -c '
import base64, hmac, json, os, sys
stored = json.load(sys.stdin)["data"]
for key in ("DB_PASSWORD", "MYSQL_ROOT_PASSWORD"):
    if not hmac.compare_digest(base64.b64decode(stored[key]), os.environ[key].encode()):
        sys.exit("Credential mismatch with existing Kubernetes Secret; restore the original Jenkins credential or rotate the MySQL account safely.")
print("Existing database credentials match.")
'
else
  # Refuse to initialize a new Secret over an existing data volume.
  if [[ -n "$(kubectl -n hospital get pvc data-database-0 --ignore-not-found -o name)" ]]; then
    echo "Existing MySQL PVC but Secret missing. Restore original credentials before proceeding." >&2
    exit 1
  fi
  # Stream a Secret to kubectl. Do not put passwords in CLI arguments or Git.
  python3 -c '
import json, os
print(json.dumps({
    "apiVersion": "v1", "kind": "Secret",
    "metadata": {"name": "hospital-db", "namespace": "hospital"},
    "type": "Opaque",
    "stringData": {k: os.environ[k] for k in ("DB_PASSWORD", "MYSQL_ROOT_PASSWORD")}
}))
' | kubectl create -f -
fi

# Reuse the original repository schema rather than rewriting it.
kubectl -n hospital create configmap hospital-init-sql \
  --from-file=init.sql=database/init.sql --dry-run=client -o yaml |
  kubectl apply -f -

kubectl apply -f kubernetes/mysql-service.yaml
kubectl apply -f kubernetes/mysql-statefulset.yaml
kubectl -n hospital rollout status statefulset/database --timeout=360s

kubectl apply -f kubernetes/backend-service.yaml
kubectl set image --local -f kubernetes/backend-deployment.yaml \
  backend="$BACKEND_IMAGE" -o yaml | kubectl apply -f -
kubectl -n hospital rollout status deployment/backend --timeout=240s

kubectl apply -f kubernetes/frontend-service.yaml
kubectl set image --local -f kubernetes/frontend-deployment.yaml \
  frontend="$FRONTEND_IMAGE" -o yaml | kubectl apply -f -
kubectl -n hospital rollout status deployment/frontend --timeout=240s

kubectl -n hospital get pods,svc,pvc
