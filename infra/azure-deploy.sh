#!/usr/bin/env bash
# Deploy Sonobolt into the resource group sonobolt-uae. Run by .github/workflows/azure-deploy.yml after its OIDC sign-in,
# or by the owner on his laptop as the fallback (az signed in, values exported from a no-history prompt; DEPLOY-FIRST.md).
#
#   infra/azure-deploy.sh what-if|image-only|full ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:<64 hex>
#
#   what-if     Bicep what-if of main.bicep with this image. Changes nothing. Missing secrets get dummy values (a what-if
#               never sends them anywhere), so it also works before the owner has entered any.
#   image-only  New image for sonobolt-web (container "web") and the jobs sonobolt-tick and sonobolt-backup. Secrets,
#               settings and every other resource stay as they are. The app must exist.
#   full        what-if, then create/update everything from main.bicep (the first deploy, and infrastructure changes),
#               then the ClamAV signatures if the share has none yet.
# Every mode except what-if refuses while a web replica is running: a second replica during the revision switch would
# write the same records share (infra/README.md), and a running replica may be serving an order. The check happens a few
# seconds before the create, so there is a small window: a visitor who wakes the app in between gets a replica that can
# overlap the new revision's for a moment (DEPLOY-FIRST.md says when to deploy). Mode full also refuses, before anything
# is created, a setting that production would refuse at start (settings_ready), so /health is never waited for in vain.
#
# Where each Container Apps secret comes from, in this order (the log names the source, never the value):
#   1. the environment variable (in Actions: a secret of the GitHub environment azure-production);
#   2. the value the live Container App already holds (so a redeploy keeps the admin token, salt, receipt key and the
#      webhook secret that stripe-setup.yml wrote);
#   3. generated with openssl (DJAI_ADMIN_TOKEN, DJAI_IP_SALT, DJAI_WORKER_RECEIPT_KEY), or for DJAI_STRIPE_WEBHOOK_SECRET a
#      placeholder that starts with whsec_ (production starts) but matches no Stripe signature (the webhook answers 400)
#      until stripe-setup.yml writes the real one. SMTP gets a placeholder on the FIRST deploy only (the SMTP username can
#      only be registered on sonobolt-comms, which this deploy creates; production starts without working mail, mail
#      fails until the owner adds the secrets and runs full again). The Stripe key has no fallback: full mode stops.
# Never add `set -x` here: it would print every value.
set -euo pipefail

mode=${1:-}
image=${2:-}
RG=sonobolt-uae
APP=sonobolt-web
DEPLOYMENT=sonobolt-infra
IMAGE_RE='^ghcr\.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:[0-9a-f]{64}$'
WEBHOOK_PLACEHOLDER_PREFIX=whsec_placeholder_stripe_setup_has_not_run_
SMTP_PLACEHOLDER_PREFIX=smtp_placeholder_not_registered_yet_

die() { echo "ERROR: $*" >&2; exit 1; }
in_actions() { [ "${GITHUB_ACTIONS:-}" = true ]; }
# Masks a value in the Actions log before anything can print it. On a laptop it prints nothing (it would show the value).
mask() { if in_actions && [ -n "$1" ]; then printf '::add-mask::%s\n' "$1"; fi; }
summary() { if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then printf '%s\n' "$*" >> "$GITHUB_STEP_SUMMARY"; else printf '%s\n' "$*"; fi; }

case "$mode" in what-if|image-only|full) ;; *) die "mode must be what-if, image-only or full";; esac
[[ $image =~ $IMAGE_RE ]] || die "image must be ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:<64 hex>"
cd "$(dirname "$0")/.."

app_exists=$(az containerapp list -g "$RG" --query "length([?name=='$APP'])" -o tsv)
existing_secrets=""
if [ "$app_exists" = 1 ]; then
  existing_secrets=$(az containerapp secret list -n "$APP" -g "$RG" --query "[].name" -o tsv)          # names only
fi

refuse_if_awake() {
  [ "$app_exists" = 1 ] || return 0
  local n
  n=$(az containerapp replica list -n "$APP" -g "$RG" --query "length(@)" -o tsv)
  [ "${n:-0}" = 0 ] || die "sonobolt-web has $n running replica(s). Retry when it has scaled to zero (5 minutes after the last request)."
}

has_secret() { case $'\n'"$existing_secrets"$'\n' in *$'\n'"$1"$'\n'*) return 0;; *) return 1;; esac; }

missing=()
take() { # ENV_VAR container-apps-secret-name fallback(generate|placeholder|require|optional)
  local var=$1 secret=$2 how=$3 val from
  val=${!var:-}
  from="environment"
  if [ -z "$val" ] && has_secret "$secret"; then
    val=$(az containerapp secret show -n "$APP" -g "$RG" --secret-name "$secret" --query value -o tsv)
    from="kept from the live Container App"
  fi
  if [ -z "$val" ]; then
    case "$how" in
      generate) val=$(openssl rand -hex 32); from="generated (new)";;
      placeholder) val=$WEBHOOK_PLACEHOLDER_PREFIX$(openssl rand -hex 16); from="PLACEHOLDER: run stripe-setup.yml";;
      first-placeholder)
        if [ "$app_exists" != 1 ]; then val=$SMTP_PLACEHOLDER_PREFIX$(openssl rand -hex 8); from="PLACEHOLDER (first deploy): mail fails"
        elif [ "$mode" = what-if ]; then val="what-if-dummy-$(openssl rand -hex 8)"; from="dummy (what-if only)"
        else missing+=("$var"); from="MISSING"; fi;;
      optional) from="not set";;
      require)
        if [ "$mode" = what-if ]; then val="what-if-dummy-$(openssl rand -hex 8)"; from="dummy (what-if only)"
        else missing+=("$var"); from="MISSING"; fi;;
    esac
  fi
  mask "$val"
  export "$var=$val"
  [ -n "$val" ] || unset "$var"
  printf '  %-28s %s\n' "$var" "$from"
}

# What src/djai/lean/web/app.py refuse_unready_production refuses on and this deploy does not fill in itself: the hosting
# provider (DJAI_SERVER_COUNTRY defaults in main.bicepparam; the email provider is set in modules/apps.bicep) and the
# country source (DJAI_BEHIND_CLOUDFLARE=1, or DJAI_GEOIP_DB naming a file that EXISTS). The records share is created by the
# first deploy, so the first deploy cannot name a GeoIP file: see DEPLOY-FIRST.md, "First deploy and the country check".
# In what-if the problems are only printed.
settings_ready() {
  local problems=() acct rel
  [ -n "${DJAI_HOSTING_PROVIDER:-}" ] || problems+=("DJAI_HOSTING_PROVIDER is empty (production refuses to start without it)")
  if [ -z "${DJAI_BEHIND_CLOUDFLARE:-}" ] && [ -z "${DJAI_GEOIP_DB:-}" ]; then
    problems+=("neither DJAI_BEHIND_CLOUDFLARE=1 nor DJAI_GEOIP_DB is set (production needs one country source)")
  elif [ -z "${DJAI_BEHIND_CLOUDFLARE:-}" ]; then
    if [ "$app_exists" != 1 ]; then
      problems+=("DJAI_GEOIP_DB is set but the records share does not exist yet: the first deploy cannot name a GeoIP file. Deploy first with DJAI_BEHIND_CLOUDFLARE=1, upload the GeoIP CSV to the share, then set DJAI_GEOIP_DB (and unset DJAI_BEHIND_CLOUDFLARE)")
    else
      acct=$(az deployment group show -g "$RG" -n "$DEPLOYMENT" --query properties.outputs.recordsAccount.value -o tsv 2>/dev/null || true)
      rel=${DJAI_GEOIP_DB#/data/}          # the share "data" is mounted at /data
      if [ "$rel" = "$DJAI_GEOIP_DB" ]; then
        problems+=("DJAI_GEOIP_DB must be a path under /data (the records share), is $DJAI_GEOIP_DB")
      elif [ -z "$acct" ]; then
        problems+=("cannot find the records account to check that DJAI_GEOIP_DB exists")
      elif [ "$(az storage file exists --account-name "$acct" --share-name data --path "$rel" --auth-mode key --query exists -o tsv)" != true ]; then
        problems+=("DJAI_GEOIP_DB $DJAI_GEOIP_DB is not on the records share yet: upload it first (production refuses a missing file)")
      fi
    fi
  fi
  [ ${#problems[@]} -eq 0 ] && return 0
  local pr
  for pr in "${problems[@]}"; do
    if [ "$mode" = what-if ]; then echo "  WARNING (full would refuse): $pr"; else echo "  ERROR: $pr" >&2; fi
  done
  [ "$mode" = what-if ] || die "production would refuse to start with these settings; nothing was deployed"
}

collect_values() {
  echo "Secret values (sources only):"
  take DJAI_SMTP_USER smtp-user first-placeholder
  take DJAI_SMTP_PASSWORD smtp-password first-placeholder
  take DJAI_STRIPE_SECRET_KEY stripe-secret-key require
  take DJAI_STRIPE_WEBHOOK_SECRET stripe-webhook-secret placeholder
  take DJAI_ADMIN_TOKEN admin-token generate
  take DJAI_IP_SALT ip-salt generate
  take DJAI_WORKER_RECEIPT_KEY worker-receipt-key generate
  take SONOBOLT_REGISTRY_TOKEN registry-password optional
  [ ${#missing[@]} -eq 0 ] || die "not set and not in the live app: ${missing[*]} (secrets of the GitHub environment azure-production)"
  if [ "$mode" = full ]; then
    case "$DJAI_STRIPE_SECRET_KEY" in rk_live_*|sk_live_*) ;; *) die "DJAI_STRIPE_SECRET_KEY is not a live key; production refuses it";; esac
  fi
  if [ -n "${SONOBOLT_REGISTRY_TOKEN:-}" ]; then
    export SONOBOLT_REGISTRY_USER=${SONOBOLT_REGISTRY_USER:-${GITHUB_REPOSITORY_OWNER:-}}
    [ -n "$SONOBOLT_REGISTRY_USER" ] || die "SONOBOLT_REGISTRY_USER (the GitHub login that owns the pull token) is empty"
  else
    echo "  no registry token: the image must be public, or the pull fails"
  fi
  export SONOBOLT_WEB_IMAGE=$image
  # The PUT of a full deploy would unbind a hostname it does not list (app.sonobolt.com, bound by the owner).
  if [ "$app_exists" = 1 ]; then
    SONOBOLT_WEB_CUSTOM_DOMAINS=$(az containerapp show -n "$APP" -g "$RG" \
      --query "properties.configuration.ingress.customDomains || \`[]\`" -o json)
    export SONOBOLT_WEB_CUSTOM_DOMAINS
    echo "  custom domains kept: $(az containerapp hostname list -n "$APP" -g "$RG" --query "[].name" -o tsv | tr '\n' ' ')"
  fi
  [ -n "${DJAI_PUBLIC_URL:-}" ] || die "DJAI_PUBLIC_URL (variable of the GitHub environment) is empty"
  [ -n "${DJAI_BACKUP_AGE_RECIPIENT:-}" ] || die "DJAI_BACKUP_AGE_RECIPIENT (variable of the GitHub environment) is empty"
  settings_ready
  # An unset GitHub variable arrives as an empty string; unset it so main.bicepparam's own default applies.
  local v
  for v in DJAI_OPERATOR_ADDRESS DJAI_OPERATOR_ADDRESS_AR DJAI_HOSTING_PROVIDER DJAI_SERVER_COUNTRY DJAI_BEHIND_CLOUDFLARE \
           DJAI_GEOIP_DB SONOBOLT_MODELS_UPLOADER_OBJECT_ID SONOBOLT_REGISTRY_USER; do
    [ -n "${!v:-}" ] || unset "$v"
  done
}

what_if() {
  az deployment group what-if -g "$RG" --name "$DEPLOYMENT" --parameters infra/main.bicepparam
}

clamav_signatures() {
  local acct n exe status i
  acct=$(az deployment group show -g "$RG" -n "$DEPLOYMENT" --query properties.outputs.recordsAccount.value -o tsv)
  # --auth-mode key: the CLI fetches the account key through the management plane (Contributor may); it is not printed.
  if [ "$(az storage directory exists --account-name "$acct" --share-name data --name clamav --auth-mode key --query exists -o tsv)" != true ]; then
    az storage directory create --account-name "$acct" --share-name data --name clamav --auth-mode key -o none
  fi
  n=$(az storage file list --account-name "$acct" --share-name data --path clamav --auth-mode key \
        --query "length([?starts_with(name, 'daily.')])" -o tsv)
  [ "${n:-0}" = 0 ] || { echo "ClamAV signatures present"; return 0; }
  echo "No ClamAV signatures yet: running sonobolt-freshclam once (clamd waits for them)"
  exe=$(az containerapp job start -n sonobolt-freshclam -g "$RG" --query name -o tsv)
  for i in $(seq 1 140); do
    status=$(az containerapp job execution show -n sonobolt-freshclam -g "$RG" --job-execution-name "$exe" --query properties.status -o tsv)
    case "$status" in
      Succeeded) break;;
      Failed|Stopped|Degraded) die "freshclam execution $exe ended $status (az containerapp job logs show -n sonobolt-freshclam -g $RG)";;
    esac
    [ "$i" -lt 140 ] || die "freshclam execution $exe still $status after 35 minutes"
    sleep 15
  done
  # No restart of the web revision: its clamd container waits for the signature files and then starts (apps.bicep).
}

wait_health() {
  local fqdn code i
  fqdn=$(az containerapp show -n "$APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)
  echo "Waiting for https://$fqdn/health (a cold start pulls the image and starts clamd)"
  for i in $(seq 1 30); do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "https://$fqdn/health" || true)
    [ "$code" = 200 ] && break
    [ "$i" -lt 30 ] || die "/health answered $code for 15 minutes (az containerapp logs show -n $APP -g $RG --container web)"
    sleep 30
  done
  summary "| FQDN | \`$fqdn\` |"
  summary "| Revision | \`$(az containerapp show -n "$APP" -g "$RG" --query properties.latestReadyRevisionName -o tsv)\` |"
  summary "| /health | 200 |"
}

current_image() {
  if [ "$app_exists" = 1 ]; then
    az containerapp show -n "$APP" -g "$RG" --query "properties.template.containers[?name=='web'].image | [0]" -o tsv
  else
    echo "(none: first deploy)"
  fi
}

summary "### Azure deploy: $mode"
summary ""
summary "| | |"
summary "|---|---|"
summary "| Image | \`$image\` |"
summary "| Previous image (rollback: image-only with this) | \`$(current_image)\` |"

case "$mode" in
  what-if)
    collect_values
    what_if
    summary "| Result | what-if only, nothing changed |"
    ;;
  image-only)
    [ "$app_exists" = 1 ] || die "sonobolt-web does not exist yet: the first deploy is mode full"
    refuse_if_awake
    az containerapp update -n "$APP" -g "$RG" --container-name web --image "$image" -o none
    az containerapp job update -n sonobolt-tick -g "$RG" --container-name tick --image "$image" -o none
    az containerapp job update -n sonobolt-backup -g "$RG" --container-name backup --image "$image" -o none
    wait_health
    ;;
  full)
    refuse_if_awake
    collect_values
    what_if
    az deployment group create -g "$RG" --name "$DEPLOYMENT" --parameters infra/main.bicepparam --query properties.outputs.webFqdn.value -o tsv
    clamav_signatures
    wait_health
    if [[ $DJAI_STRIPE_WEBHOOK_SECRET == "$WEBHOOK_PLACEHOLDER_PREFIX"* ]]; then
      summary "| Stripe webhook | **placeholder**: run stripe-setup.yml before any order |"
    fi
    if [[ $DJAI_SMTP_USER == "$SMTP_PLACEHOLDER_PREFIX"* || $DJAI_SMTP_PASSWORD == "$SMTP_PLACEHOLDER_PREFIX"* ]]; then
      summary "| Mail | **placeholder**: register the SMTP username on sonobolt-comms, add DJAI_SMTP_USER and DJAI_SMTP_PASSWORD, run full again |"
    fi
    ;;
esac
