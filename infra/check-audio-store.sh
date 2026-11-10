#!/usr/bin/env bash
# Run after every deploy, and monthly for the evidence export (docs/legal/DELETION-PROOF.md 2.3).
# Reads the LIVE audio and backup accounts and fails if any protective setting differs from OPS-PER-USE.
# Usage: infra/check-audio-store.sh [resource-group]   (needs `az login`; reads settings only)
set -euo pipefail
rg="${1:-sonobolt-uae}"
fail=0
check() { # label actual expected
  if [ "$2" != "$3" ]; then echo "FAIL  $1: is '$2', must be '$3'"; fail=1; else echo "ok    $1 = $2"; fi
}
for kind in aud bak; do
  acct=$(az storage account list -g "$rg" --query "[?starts_with(name,'sb$kind')].name | [0]" -o tsv)
  [ -n "$acct" ] || { echo "FAIL  no sb$kind* storage account in $rg"; exit 1; }
  echo "== $acct"
  check "$acct allowSharedKeyAccess" "$(az storage account show -g "$rg" -n "$acct" --query allowSharedKeyAccess -o tsv)" "false"
  check "$acct allowBlobPublicAccess" "$(az storage account show -g "$rg" -n "$acct" --query allowBlobPublicAccess -o tsv)" "false"
  check "$acct location" "$(az storage account show -g "$rg" -n "$acct" --query primaryLocation -o tsv)" "uaenorth"
  props() { az storage account blob-service-properties show -g "$rg" --account-name "$acct" --query "$1" -o tsv; }
  check "$acct blob soft delete" "$(props deleteRetentionPolicy.enabled)" "false"
  check "$acct container soft delete" "$(props containerDeleteRetentionPolicy.enabled)" "false"
  check "$acct versioning" "$(props isVersioningEnabled)" "false"
  check "$acct change feed" "$(props 'changeFeed.enabled || `false`')" "false"
  check "$acct restore policy" "$(props 'restorePolicy.enabled || `false`')" "false"
  if [ "$kind" = aud ]; then
    check "$acct replication" "$(az storage account show -g "$rg" -n "$acct" --query sku.name -o tsv)" "Standard_LRS"
    check "$acct lifecycle days" "$(az storage account management-policy show -g "$rg" --account-name "$acct" --query 'policy.rules[0].definition.actions.baseBlob.delete.daysAfterCreationGreaterThan' -o tsv)" "2"
  else
    check "$acct replication" "$(az storage account show -g "$rg" -n "$acct" --query sku.name -o tsv)" "Standard_GRS"
  fi
done
exit $fail
