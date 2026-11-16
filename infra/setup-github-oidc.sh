#!/usr/bin/env bash
# ONE-TIME owner step: let .github/workflows/azure-deploy.yml sign in to Azure with OIDC, so no secret for Azure itself
# exists anywhere (no client secret, no password). Run it on your own machine where `az login` is done with your account
# (Owner of the subscription) and `gh auth login` is done too: GitHub is set up FIRST, and the script stops before it touches
# Azure if `gh` is missing or the main-only branch rule cannot be read back. Azure Cloud Shell (bash) has both tools.
#
#   bash infra/setup-github-oidc.sh
#
# Safe to run again: everything is looked up first and only created when missing. It creates or reuses:
#   1. (GitHub, first) the environment "azure-production" with deployment branch main only, read back to confirm (you as
#      required reviewer where GitHub allows it), and the repository's OIDC subject template repo+context+ref, so a token's
#      subject names the environment AND the branch. NOTE: this template applies to every OIDC workflow of the repository;
#      azure-deploy.yml is the only one;
#   2. Entra app registration "sonobolt-deploy" and its service principal (no client secret is ever created);
#   3. a federated credential: GitHub may sign in as that app only from a job running in the environment "azure-production"
#      on refs/heads/main of this repository (an older credential with the previous subject is replaced);
#   4. two role assignments, on the resource group sonobolt-uae only (nothing on the subscription):
#      - Contributor;
#      - Role Based Access Control Administrator, with a condition: it may add or remove ONLY the two roles the template
#        assigns (Storage Blob Data Contributor, Storage Blob Delegator; infra/modules/storage.bicep), and only for
#        service principals and users (no groups);
#   5. the environment's variables AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID, SONOBOLT_REGISTRY_USER (identifiers).
# It never creates, reads or prints a secret. The secrets of the environment are entered by you afterwards (printed at the end).
set -euo pipefail

SUBSCRIPTION_ID=${SUBSCRIPTION_ID:-cef64f52-2166-4c4e-bf81-362fed6b1ca8}
RESOURCE_GROUP=${RESOURCE_GROUP:-sonobolt-uae}
REPO=${REPO:-ahmadmhdnabilalzain-bot/djai-engine}
DEPLOY_ENV=${DEPLOY_ENV:-azure-production}
APP_NAME=${APP_NAME:-sonobolt-deploy}
CRED_NAME=github-${DEPLOY_ENV}
# With the subject template repo+context+ref (set below) GitHub's sub claim is repo:OWNER/REPO:environment:NAME:ref:REF,
# except that repositories created after 15 July 2026 (this one) get GitHub's immutable subject: the owner's and the
# repository's numeric ids follow their names, repo:OWNER@OWNER_ID/REPO@REPO_ID:... (GitHub changelog 2026-04-23).
# The first azure-deploy run on 10 Nov 2026 was refused (AADSTS700213) with exactly that subject. The ids never change,
# even if the repository is renamed or moved; they are read from GitHub when gh is signed in, else these defaults.
OWNER_ID=${OWNER_ID:-$(gh api "repos/$REPO" --jq .owner.id 2>/dev/null || echo 286641016)}
REPO_ID=${REPO_ID:-$(gh api "repos/$REPO" --jq .id 2>/dev/null || echo 1408814680)}
SUBJECT="repo:${REPO%%/*}@${OWNER_ID}/${REPO##*/}@${REPO_ID}:environment:${DEPLOY_ENV}:ref:refs/heads/main"

# Built-in role definition ids (the same in every tenant).
ROLE_CONTRIBUTOR=b24988ac-6180-42a0-ab88-20f7382dd24c
ROLE_RBAC_ADMIN=f58310d9-a9f6-439a-9e8d-f62e7b41a168
ROLE_BLOB_DATA_CONTRIBUTOR=ba92f5b4-2d11-453d-a403-e96b0029c9fe
ROLE_BLOB_DELEGATOR=db58b8e5-c6ad-4a2a-8342-4190687cbf4a

say() { printf '\n== %s\n' "$*"; }

command -v az >/dev/null || { echo "az (Azure CLI) is not installed"; exit 1; }
az account show >/dev/null 2>&1 || { echo "Run 'az login' first."; exit 1; }

# ---- GitHub first: nothing is created in Azure until the environment is limited to main (a federated credential that
# trusts the environment is only as safe as the environment's branch rule).
manual_clicks() {
  cat <<EOF
Nothing was created in Azure. Do this in the browser (or run 'gh auth login'), then RE-RUN this script:
GitHub > $REPO > Settings > Environments > New environment > name: $DEPLOY_ENV > Configure environment:
  - Required reviewers: tick, add yourself; leave "Prevent self-review" OFF (if the box is missing, your plan does not
    offer it for a private repository; continue without it).
  - Deployment branches and tags: "Selected branches and tags" > Add rule > main (and no other rule).
The OIDC subject template can only be set through the API, so 'gh auth login' is needed anyway:
  echo '{"use_default":false,"include_claim_keys":["repo","context","ref"]}' | gh api -X PUT repos/$REPO/actions/oidc/customization/sub --input -
EOF
}
{ command -v gh >/dev/null && gh auth status >/dev/null 2>&1; } || { echo "gh is missing or not signed in."; manual_clicks; exit 1; }

say "GitHub environment $DEPLOY_ENV of $REPO"
owner_login=${REPO%%/*}
owner_id=$(gh api "users/$owner_login" --jq .id)
branch_only='"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}'
# Required reviewers in a PRIVATE repository need a paid GitHub plan; without it the first call fails and the
# environment is created with the branch rule only (said below).
if printf '{"reviewers":[{"type":"User","id":%s}],"prevent_self_review":false,%s}' "$owner_id" "$branch_only" |
    gh api -X PUT "repos/$REPO/environments/$DEPLOY_ENV" --input - >/dev/null 2>&1; then
  echo "environment ready; required reviewer: $owner_login"
elif printf '{%s}' "$branch_only" | gh api -X PUT "repos/$REPO/environments/$DEPLOY_ENV" --input - >/dev/null; then
  echo "WARNING: GitHub refused a required reviewer on this plan. The environment exists, limited to branch main,"
  echo "         but a run does not wait for your approval. See docs/DEPLOY-FIRST.md, 'Deploys from GitHub Actions'."
else
  echo "GitHub refused to create the environment (environments in private repositories need GitHub Pro or higher)."
  manual_clicks
  exit 1
fi
if ! gh api "repos/$REPO/environments/$DEPLOY_ENV/deployment-branch-policies" --jq '.branch_policies[].name' | grep -qx main; then
  gh api -X POST "repos/$REPO/environments/$DEPLOY_ENV/deployment-branch-policies" -f name=main -f type=branch >/dev/null
fi
# Read it back: the policy must be "custom branches" and the rules exactly {main}.
custom=$(gh api "repos/$REPO/environments/$DEPLOY_ENV" --jq '.deployment_branch_policy.custom_branch_policies')
rules=$(gh api "repos/$REPO/environments/$DEPLOY_ENV/deployment-branch-policies" --jq '[.branch_policies[].name] | sort | join(",")')
if [ "$custom" != true ] || [ "$rules" != main ]; then
  echo "The environment's deployment branches could not be confirmed as 'main only' (custom=$custom, rules=$rules)."
  manual_clicks
  exit 1
fi
echo "deployment branches: main only (read back)"

# Subject = repo + environment + ref, so the federated credential below also pins the branch.
echo '{"use_default":false,"include_claim_keys":["repo","context","ref"]}' |
  gh api -X PUT "repos/$REPO/actions/oidc/customization/sub" --input - >/dev/null ||
  { echo "Could not set the repository's OIDC subject template."; manual_clicks; exit 1; }
sub_keys=$(gh api "repos/$REPO/actions/oidc/customization/sub" --jq '[.use_default, (.include_claim_keys | join(","))] | join(" ")')
[ "$sub_keys" = "false repo,context,ref" ] || { echo "OIDC subject template reads back as '$sub_keys'."; manual_clicks; exit 1; }
echo "OIDC subject template: repo, context, ref (read back)"

# ---- Azure
az account set --subscription "$SUBSCRIPTION_ID"
TENANT_ID=$(az account show --query tenantId -o tsv)
SCOPE=$(az group show -n "$RESOURCE_GROUP" --query id -o tsv)          # fails if the group is missing: it is never created

say "App registration $APP_NAME"
APP_ID=$(az ad app list --display-name "$APP_NAME" --query "[0].appId" -o tsv)
if [ -z "$APP_ID" ]; then
  APP_ID=$(az ad app create --display-name "$APP_NAME" --sign-in-audience AzureADMyOrg --query appId -o tsv)
  echo "created, client id $APP_ID"
else
  echo "exists, client id $APP_ID"
fi
SP_ID=$(az ad sp list --filter "appId eq '$APP_ID'" --query "[0].id" -o tsv)
if [ -z "$SP_ID" ]; then
  SP_ID=$(az ad sp create --id "$APP_ID" --query id -o tsv)
  echo "service principal created"
fi
echo "service principal object id $SP_ID"

say "Federated credential $CRED_NAME"
existing_subject=$(az ad app federated-credential list --id "$APP_ID" --query "[?name=='$CRED_NAME'].subject | [0]" -o tsv)
if [ "$existing_subject" = "$SUBJECT" ]; then
  echo "exists: $SUBJECT"
else
  if [ -n "$existing_subject" ]; then
    echo "exists with another subject ($existing_subject): replacing it"
    az ad app federated-credential delete --id "$APP_ID" --federated-credential-id "$CRED_NAME"
  fi
  az ad app federated-credential create --id "$APP_ID" --parameters "{
    \"name\": \"$CRED_NAME\",
    \"issuer\": \"https://token.actions.githubusercontent.com\",
    \"subject\": \"$SUBJECT\",
    \"audiences\": [\"api://AzureADTokenExchange\"],
    \"description\": \"GitHub Actions, environment $DEPLOY_ENV of $REPO (azure-deploy.yml)\"
  }" --query subject -o tsv
fi

# --assignee-object-id with the principal type avoids a Graph lookup, which fails for a few minutes after the service
# principal is created.
assignment_ids() { # role-id -> ids of this principal's assignments of that role at exactly the group scope
  az role assignment list --scope "$SCOPE" \
    --query "[?principalId=='$SP_ID' && ends_with(roleDefinitionId, '$1')].id" -o tsv
}
assign() { # role-id [condition]
  if [ $# -eq 2 ]; then
    az role assignment create --assignee-object-id "$SP_ID" --assignee-principal-type ServicePrincipal \
      --role "$1" --scope "$SCOPE" --condition "$2" --condition-version 2.0 --query id -o tsv
  else
    az role assignment create --assignee-object-id "$SP_ID" --assignee-principal-type ServicePrincipal \
      --role "$1" --scope "$SCOPE" --query id -o tsv
  fi
}

say "Role Contributor on $RESOURCE_GROUP"
if [ -n "$(assignment_ids "$ROLE_CONTRIBUTOR")" ]; then echo "exists"; else assign "$ROLE_CONTRIBUTOR"; fi

# Microsoft's "constrain roles and principal types" condition: a role assignment may be written or deleted only for these
# two roles and only for a service principal (the template's managed identities) or a user (the optional
# SONOBOLT_MODELS_UPLOADER_OBJECT_ID, the owner), never for a group. Write has request attributes; delete has none, so
# delete is checked on the existing assignment (@Resource).
ALLOWED="$ROLE_BLOB_DATA_CONTRIBUTOR, $ROLE_BLOB_DELEGATOR"
TYPES="'ServicePrincipal', 'User'"
RA=Microsoft.Authorization/roleAssignments
CONDITION="((!(ActionMatches{'$RA/write'})) OR (@Request[$RA:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {$ALLOWED} AND @Request[$RA:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {$TYPES})) AND ((!(ActionMatches{'$RA/delete'})) OR (@Resource[$RA:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {$ALLOWED} AND @Resource[$RA:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {$TYPES}))"

say "Role Based Access Control Administrator on $RESOURCE_GROUP, limited to the two blob roles"
strip() { tr -d ' \n\t' | tr '[:upper:]' '[:lower:]'; }
want=$(printf '%s' "$CONDITION" | strip)
keep=""
for id in $(assignment_ids "$ROLE_RBAC_ADMIN"); do
  have=$(az role assignment list --scope "$SCOPE" --query "[?id=='$id'].condition | [0]" -o tsv | strip)
  if [ "$have" = "$want" ] && [ -z "$keep" ]; then
    keep=$id
  else
    echo "removing an assignment with another (or no) condition: $id"          # never leave an unconditioned one
    az role assignment delete --ids "$id"
  fi
done
if [ -n "$keep" ]; then echo "exists with the condition"; else assign "$ROLE_RBAC_ADMIN" "$CONDITION"; fi

say "Identifiers for GitHub (not secrets)"
echo "AZURE_CLIENT_ID=$APP_ID"
echo "AZURE_TENANT_ID=$TENANT_ID"
echo "AZURE_SUBSCRIPTION_ID=$SUBSCRIPTION_ID"

say "GitHub environment variables"
gh variable set AZURE_CLIENT_ID --env "$DEPLOY_ENV" --repo "$REPO" --body "$APP_ID"
gh variable set AZURE_TENANT_ID --env "$DEPLOY_ENV" --repo "$REPO" --body "$TENANT_ID"
gh variable set AZURE_SUBSCRIPTION_ID --env "$DEPLOY_ENV" --repo "$REPO" --body "$SUBSCRIPTION_ID"
gh variable set SONOBOLT_REGISTRY_USER --env "$DEPLOY_ENV" --repo "$REPO" --body "$owner_login"

say "Your next step: the environment's secrets and owner facts (docs/DEPLOY-FIRST.md, 'Deploys from GitHub Actions')"
cat <<EOF
Enter each SECRET yourself; gh asks for the value with hidden input (or: environment page > Environment secrets > Add):
  gh secret set DJAI_STRIPE_SECRET_KEY --env $DEPLOY_ENV --repo $REPO      # the LIVE restricted key, rk_live_...
  gh secret set GHCR_PULL_TOKEN        --env $DEPLOY_ENV --repo $REPO      # classic PAT, scope read:packages only
  gh secret set STRIPE_SETUP_KEY       --env $DEPLOY_ENV --repo $REPO      # for stripe-setup.yml (its own doc)
  after the first deploy has created sonobolt-comms and you registered the SMTP username:
  gh secret set DJAI_SMTP_USER         --env $DEPLOY_ENV --repo $REPO
  gh secret set DJAI_SMTP_PASSWORD     --env $DEPLOY_ENV --repo $REPO
Not needed: DJAI_STRIPE_WEBHOOK_SECRET (stripe-setup.yml writes it into Azure), and the admin token, IP salt and receipt
key (the deploy generates them once and then keeps Azure's values).
Non-secret VARIABLES (owner facts), for example:
  gh variable set DJAI_PUBLIC_URL --env $DEPLOY_ENV --repo $REPO --body https://app.sonobolt.com
  gh variable set DJAI_BACKUP_AGE_RECIPIENT --env $DEPLOY_ENV --repo $REPO --body age1...
  gh variable set DJAI_OPERATOR_ADDRESS --env $DEPLOY_ENV --repo $REPO --body "..."
  (also DJAI_OPERATOR_ADDRESS_AR, DJAI_HOSTING_PROVIDER, and DJAI_BEHIND_CLOUDFLARE or DJAI_GEOIP_DB: open question in the doc)
Never paste a secret into a chat or a Claude session.
EOF
