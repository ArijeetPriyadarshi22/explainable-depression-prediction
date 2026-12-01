#!/usr/bin/env bash
set -euo pipefail

fail() { printf '%s\n' "$1" >&2; exit 1; }

namespace=xai-stage
: "${IMAGE_REPOSITORY:?}" "${API_DIGEST:?}" "${WORKER_DIGEST:?}" "${XAI_SMOKE_URL:?}" "${XAI_SMOKE_TOKEN:?}"

[[ "$API_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] || fail "Invalid API digest."
[[ "$WORKER_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] || fail "Invalid worker digest."
[[ "$XAI_SMOKE_URL" == https://* ]] || fail "Staging smoke requires HTTPS."
[[ "$IMAGE_REPOSITORY" =~ ^[0-9]{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/[a-z0-9/_-]+$ ]] || fail "Invalid ECR repository."

kube() { kubectl --namespace "$namespace" "$@"; }

previous_api="$(kube get deployment/xai-api -o jsonpath='{.spec.template.spec.containers[?(@.name=="api")].image}')"
previous_worker="$(kube get deployment/xai-worker -o jsonpath='{.spec.template.spec.containers[?(@.name=="worker")].image}')"
[[ "$previous_api" =~ @sha256:[0-9a-f]{64}$ ]] || fail "Previous API image must be pinned by digest."
[[ "$previous_worker" =~ @sha256:[0-9a-f]{64}$ ]] || fail "Previous worker image must be pinned by digest."

rollout() {
  kube rollout status deployment/xai-api --timeout=180s &&
    kube rollout status deployment/xai-worker --timeout=180s
}

rollback() {
  trap - ERR
  printf '%s\n' "Release failed. Restoring both previous image digests." >&2
  local rollback_failed=0
  kube set image deployment/xai-api "api=$previous_api" || rollback_failed=1
  kube set image deployment/xai-worker "worker=$previous_worker" || rollback_failed=1
  rollout || rollback_failed=1
  if [[ "$rollback_failed" != 0 ]]; then
    printf '%s\n' "Rollback failed. Follow the staging recovery runbook." >&2
  fi
  exit 1
}

trap rollback ERR
kube set image deployment/xai-api "api=$IMAGE_REPOSITORY@$API_DIGEST"
kube set image deployment/xai-worker "worker=$IMAGE_REPOSITORY@$WORKER_DIGEST"
rollout
python scripts/check_staging.py --count 2
trap - ERR
