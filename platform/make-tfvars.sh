#!/bin/bash
# Writes terraform.tfvars from your own Azure sign-in and your current public
# address, so the values are never typed, pasted or shown on screen.
#
#   bash make-tfvars.sh you@example.com
#
# terraform.tfvars is ignored by git. Run this again when your address changes.
set -euo pipefail

email="${1:-}"
if [[ -z "$email" ]]; then
  echo "Give the address for budget warnings:  bash make-tfvars.sh you@example.com" >&2
  exit 1
fi

file="terraform.tfvars"
suffix=""
setup_job="false"
apps="false"
if [[ -f "$file" ]] && ! grep -q "00000000-0000" "$file"; then
  # Keep the suffix already in use. A new one would rename every resource.
  suffix="$(sed -n 's/^unique_suffix *= *"\(.*\)"/\1/p' "$file")"
  # Keep the stage the lab is at. Resetting these would plan to remove the apps.
  setup_job="$(sed -n 's/^deploy_setup_job *= *\(.*\)/\1/p' "$file")"
  apps="$(sed -n 's/^deploy_apps *= *\(.*\)/\1/p' "$file")"
fi
if [[ -z "$suffix" ]]; then
  suffix="$(openssl rand -hex 3)"
fi

tenant="$(az account show --query tenantId -o tsv)"
subscription="$(az account show --query id -o tsv)"
address="$(curl -fsS https://api.ipify.org)"

cat > "$file" <<TFVARS
tenant_id           = "$tenant"
subscription_id     = "$subscription"
location            = "westus2"
unique_suffix       = "$suffix"
allowed_source_cidr = "$address/32"
deploy_setup_job    = ${setup_job:-false}
deploy_apps         = ${apps:-false}
alert_email         = "$email"
TFVARS

echo "Wrote $file. Values not shown."
echo "Subscription: $(az account show --query name -o tsv)"
