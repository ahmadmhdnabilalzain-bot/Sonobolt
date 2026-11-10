#!/usr/bin/env bash
# Deploy Sonobolt into the resource group sonobolt-uae. Run by .github/workflows/azure-deploy.yml after its OIDC sign-in,
# or by the owner on his laptop as the fallback (az signed in, values exported from a no-history prompt; DEPLOY-FIRST.md).
#
#   infra/azure-deploy.sh what-if|image-only|full ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:<64 hex>
#
#   what-if     Bicep what-if of main.bicep with this image. Changes nothing. Missing secrets get dummy values (a what-if
#               never sends them anywhere), so it also works before the owner has entered any.
#   image-only  New image for sonobolt-web (container "web") and the jobs sonobolt-tick and sonobolt-backup (if it exists).
#               Secrets, settings and every other resource stay as they are. The app must exist.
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
# provider (the workflow and main.bicepparam give defaults; the email provider is set in modules/apps.bicep) and the
# country source (DJAI_BEHIND_CLOUDFLARE=1, or DJAI_GEOIP_DB naming a file that EXISTS). DJAI_GEOIP_DB is one of two kinds:
#   - a path under /opt/geoip/: the DB-IP Lite CSV baked into the image (Dockerfile). It cannot be checked from here (it
#     is inside the image, not on Azure), and needs no share, so it is accepted on the first deploy too. That is safe:
#     production's own refuse_unready_production checks the file when the web container starts and refuses to start
#     without it, so a wrong path or an image without the file shows as a failed /health in wait_health, not as a
#     running app without a country check (the previous revision keeps serving until the new one is ready).
#   - a path under /data/: a file on the records share, checked here. The share is created by the first deploy, so the
#     first deploy cannot name one: see DEPLOY-FIRST.md, "First deploy and the country check".
# In what-if the problems are only printed.
settings_ready() {
  local problems=() acct rel
  [ -n "${DJAI_HOSTING_PROVIDER:-}" ] || problems+=("DJAI_HOSTING_PROVIDER is empty (production refuses to start without it)")
  if [ -z "${DJAI_BEHIND_CLOUDFLARE:-}" ] && [ -z "${DJAI_GEOIP_DB:-}" ]; then
    problems+=("neither DJAI_BEHIND_CLOUDFLARE=1 nor DJAI_GEOIP_DB is set (production needs one country source)")
  elif [ -n "${DJAI_BEHIND_CLOUDFLARE:-}" ]; then
    :
  elif [[ $DJAI_GEOIP_DB == /opt/geoip/* ]]; then
    case "$DJAI_GEOIP_DB" in
      */../*|*/./*|*/) problems+=("DJAI_GEOIP_DB must name a file under /opt/geoip/, is $DJAI_GEOIP_DB");;
      *) echo "  DJAI_GEOIP_DB $DJAI_GEOIP_DB is inside the image: production checks it at start (/health shows it)";;
    esac
  else
    if [ "$app_exists" != 1 ]; then
      problems+=("DJAI_GEOIP_DB is set but the records share does not exist yet: the first deploy cannot name a file there. Use the image's copy (DJAI_GEOIP_DB=/opt/geoip/dbip-country-lite.csv, the workflow default) for the first deploy")
    else
      acct=$(az deployment group show -g "$RG" -n "$DEPLOYMENT" --query properties.outputs.recordsAccount.value -o tsv 2>/dev/null || true)
      rel=${DJAI_GEOIP_DB#/data/}          # the share "data" is mounted at /data
      if [ "$rel" = "$DJAI_GEOIP_DB" ]; then
        problems+=("DJAI_GEOIP_DB must be a path under /opt/geoip/ (in the image) or /data/ (the records share), is $DJAI_GEOIP_DB")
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
  # The backup recipient is an age PUBLIC key (age1...). Empty: main.bicep creates no backup job (backups OFF, the
  # summary says so). A private key pasted by mistake is refused, and never printed. (The prefix is split in two so that
  # infra-check.yml's scan for private keys in infra/ does not match this line.)
  local secret_prefix="AGE-SECRET""-KEY-"
  case "${DJAI_BACKUP_AGE_RECIPIENT:-}" in
    "") echo "  DJAI_BACKUP_AGE_RECIPIENT  not set: no backup job (backups OFF until the owner sets it and redeploys)";;
    "$secret_prefix"*|"${secret_prefix,,}"*) mask "$DJAI_BACKUP_AGE_RECIPIENT"
      die "DJAI_BACKUP_AGE_RECIPIENT holds an age PRIVATE key. Delete that variable now, keep key.txt offline, and set the public key (age1..., the 'Public key:' line of age-keygen)";;
    age1*) [[ $DJAI_BACKUP_AGE_RECIPIENT =~ ^age1[02-9ac-hj-np-z]{58,}$ ]] \
             || die "DJAI_BACKUP_AGE_RECIPIENT is not a well-formed age public key (age1 + bech32)"
           echo "  DJAI_BACKUP_AGE_RECIPIENT  set: nightly backup job sonobolt-backup";;
    *) die "DJAI_BACKUP_AGE_RECIPIENT must be an age public key starting with age1";;
  esac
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

backup_summary() {
  if [ -n "${DJAI_BACKUP_AGE_RECIPIENT:-}" ]; then
    summary "| Backups | on: sonobolt-backup nightly 02:30 UTC, encrypted to the age key in DJAI_BACKUP_AGE_RECIPIENT |"
  else
    local note=""
    # A full deploy never deletes: a backup job made by an earlier deploy with a key would keep its old settings.
    if [ "$(az containerapp job list -g "$RG" --query "length([?name=='sonobolt-backup'])" -o tsv)" = 1 ]; then
      note=" (an older sonobolt-backup job still exists with its earlier settings)"
    fi
    summary "| Backups | **backups OFF: set DJAI_BACKUP_AGE_RECIPIENT and redeploy** (mode full)$note |"
    if in_actions; then echo "::warning::backups OFF: set DJAI_BACKUP_AGE_RECIPIENT and redeploy$note"
    else echo "WARNING: backups OFF: set DJAI_BACKUP_AGE_RECIPIENT and redeploy$note"; fi
  fi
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
    backup_summary
    ;;
  image-only)
    [ "$app_exists" = 1 ] || die "sonobolt-web does not exist yet: the first deploy is mode full"
    refuse_if_awake
    az containerapp update -n "$APP" -g "$RG" --container-name web --image "$image" -o none
    az containerapp job update -n sonobolt-tick -g "$RG" --container-name tick --image "$image" -o none
    if [ "$(az containerapp job list -g "$RG" --query "length([?name=='sonobolt-backup'])" -o tsv)" = 1 ]; then
      az containerapp job update -n sonobolt-backup -g "$RG" --container-name backup --image "$image" -o none
    else
      summary "| Backups | **OFF**: set DJAI_BACKUP_AGE_RECIPIENT and redeploy (mode full) |"
    fi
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
    backup_summary
    ;;
esac
