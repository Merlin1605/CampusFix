#!/usr/bin/env bash
# Deployment complet: infrastructură + cod. Se poate rula de oricâte ori.
#   LOCATION=<regiune> ALERT_EMAIL=<email> ./scripts/deploy.sh
#   LOCATION=... ALERT_EMAIL=... ./scripts/deploy.sh code    # doar codul
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON=$(command -v python3 || command -v python)

if [ "${1:-all}" != "code" ]; then
  : "${LOCATION:?Setează LOCATION}" "${ALERT_EMAIL:?Setează ALERT_EMAIL}"
  export TF_VAR_subscription_id=$(az account show --query id -o tsv)
  export TF_VAR_location="$LOCATION" TF_VAR_alert_email="$ALERT_EMAIL"
  export TF_VAR_deployer_ip=$(curl -fsS https://api.ipify.org)
  export TF_VAR_fault_injection="${FAULT_INJECTION:-false}"
  # Pe un abonament nou, serviciile trebuie înregistrate o singură dată.
  for provider in Web Storage KeyVault DBforPostgreSQL Network Insights OperationalInsights AlertsManagement ManagedIdentity; do
    az provider register --namespace "Microsoft.$provider" --wait
  done
  terraform -chdir=infra init -input=false
  terraform -chdir=infra apply   # arată planul și cere confirmare
fi

out() { terraform -chdir=infra output -raw "$1"; }
RG=$(out resource_group)

"$PYTHON" scripts/package.py web dist/web.zip
"$PYTHON" scripts/package.py functions dist/functions.zip
az webapp deploy -g "$RG" -n "$(out web_app)" --src-path dist/web.zip --type zip --track-status false
az functionapp deployment source config-zip -g "$RG" -n "$(out function_app)" --src dist/functions.zip --build-remote true

URL=$(out url)
echo "Aștept pornirea aplicației: $URL"
for _ in $(seq 40); do
  if curl -fsS -m 10 "$URL/healthz"; then
    echo; echo "Gata: $URL"
    echo "Parola pentru contul admin: az keyvault secret show --vault-name $(out key_vault) -n admin-password --query value -o tsv"
    exit 0
  fi
  sleep 10
done
echo "Aplicația nu răspunde. Log-uri: az webapp log tail -g $RG -n $(out web_app)" >&2
exit 1
