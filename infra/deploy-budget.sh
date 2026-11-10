#!/usr/bin/env bash
# Deploy (or redeploy) the one subscription budget, infra/budget.bicep. Run by the owner where `az` is signed in.
#
# Why a script: Azure refuses to change an existing budget's start date, and a NEW budget may not start before the current
# month. So a redeploy must send the live budget's own start date, and a first deploy the first of this month (the
# template's default). This reads which case it is. Extra arguments go to `az deployment sub create`, for example
#   infra/deploy-budget.sh --parameters amount=60
set -euo pipefail

name=sonobolt-subscription-monthly
cd "$(dirname "$0")/.."

# The subscription-scope list; a billing-account budget (the old portal one) is not in it and is not touched.
start=$(az consumption budget list --query "[?name=='$name'].timePeriod.startDate | [0]" -o tsv)
args=()
if [ -n "$start" ]; then
  start=${start:0:10}          # 2026-11-01T00:00:00Z -> 2026-11-01
  echo "Budget $name exists, start date $start: keeping it."
  args=(--parameters "startDate=$start")
else
  echo "Budget $name does not exist yet: it will start on the first of this month (UTC)."
fi

# ${args[@]+...}: an empty array under `set -u` is an error in bash 3.2 (macOS).
az deployment sub create --location uaenorth --name sonobolt-budget --template-file infra/budget.bicep \
  ${args[@]+"${args[@]}"} "$@" --query properties.outputs -o json
az consumption budget show --budget-name "$name" \
  --query "{amount:amount,grain:timeGrain,start:timePeriod.startDate,alerts:notifications.*.[thresholdType,threshold]}" -o json
