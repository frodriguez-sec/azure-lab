#!/usr/bin/env bash
# Fails if a container app or job in this folder defines a secret.
# The reason is in docs/decisions/0018-container-apps-hold-no-secrets.md.
set -euo pipefail

cd "$(dirname "$0")"

if grep -nE '^[[:space:]]*(dynamic[[:space:]]+"secret"|secret)[[:space:]]*\{' -- *.tf; then
  echo
  echo "A secret block was found in the platform configuration."
  echo "Container apps hold no secrets. An app that needs one reads it from Key Vault"
  echo "at run time with its managed identity."
  echo "See docs/decisions/0018-container-apps-hold-no-secrets.md."
  exit 1
fi

echo "No secret blocks in the platform configuration."
