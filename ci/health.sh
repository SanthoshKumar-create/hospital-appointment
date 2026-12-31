#!/usr/bin/env bash
set -euo pipefail
# Query the node's private IPv4 address; no AWS public IP needed inside CI.
node_ip="$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')"
test -n "$node_ip"
base="http://$node_ip:30080"
for (( attempt=1; attempt<=15; attempt++ )); do
  if curl -fsS --max-time 8 "$base/api/health" &&
     curl -fsS --max-time 8 "$base/api/appointments" >/dev/null &&
     curl -fsS --max-time 8 "$base/" >/dev/null; then
    echo
    echo "Kubernetes frontend, backend and database health checks passed."
    exit 0
  fi
  sleep 3
done
echo "Application health check failed." >&2
exit 1
