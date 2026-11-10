#!/usr/bin/env bash
# ONE-TIME owner step: let .github/workflows/azure-deploy.yml sign in to Azure with OIDC, so no secret for Azure itself
# exists anywhere (no client secret, no password). Run it on your own machine where `az login` is done with your account
# (Owner of the subscription); `gh auth login` is optional. Azure Cloud Shell (bash) also has both tools.
#
#   bash infra/setup-github-oidc.sh
#
# Safe to run again: everything is looked up first and only created when missing. It creates or reuses:
#   1. Entra app registration "sonobolt-deploy" and its service principal (no client secret is ever created);
#   2. a federated credential: GitHub may sign in as that app only from a job running in the GitHub environment
#      "azure-production" of this repository;
#   3. two role assignments, on the resource group sonobolt-uae only (nothing on the subscription):
#      - Contributor;
#      - Role Based Access Control Administrator, with a condition: it may add or remove ONLY the two roles the template
#        assigns (Storage Blob Data Contributor, Storage Blob Delegator; infra/modules/storage.bicep).
#   4. with `gh`: the GitHub environment "azure-production" (only branch main; you as required reviewer where GitHub allows
#      it) and its three variables AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID. They are identifiers, not secrets.
# It never creates, reads or prints a secret. The secrets of the environment are entered by you afterwards (printed at the end).
set -euo pipefail

SUBSCRIPTION_ID=${SUBSCRIPTION_ID:-cef64f52-2166-4c4e-bf81-362fed6b1ca8}
RESOURCE_GROUP=${RESOURCE_GROUP:-sonobolt-uae}
REPO=${REPO:-ahmadmhdnabilalzain-bot/djai-engine}
DEPLOY_ENV=${DEPLOY_ENV:-azure-production}
APP_NAME=${APP_NAME:-sonobolt-deploy}
CRED_NAME=github-${DEPLOY_ENV}
SUBJECT="repo:${REPO}:environment:${DEPLOY_ENV}"

# Built-in role definition ids (the same in every tenant).
ROLE_CONTRIBUTOR=b24988ac-6180-42a0-ab88-20f7382dd24c
ROLE_RBAC_ADMIN=f58310d9-a9f6-439a-9e8d-f62e7b41a168
ROLE_BLOB_DATA_CONTRIBUTOR=ba92f5b4-2d11-453d-a403-e96b0029c9fe
ROLE_BLOB_DELEGATOR=db58b8e5-c6ad-4a2a-8342-4190687cbf4a

say() { printf '\n== %s\n' "$*"; }

command -v az >/dev/null || { echo "az (Azure CLI) is not installed"; exit 1; }
az account show >/dev/null 2>&1 || { echo "Run 'az login' first."; exit 1; }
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

# Microsoft's "constrain roles" condition: a role assignment may be written or deleted only for these two roles.
ALLOWED="$ROLE_BLOB_DATA_CONTRIBUTOR, $ROLE_BLOB_DELEGATOR"
CONDITION="((!(ActionMatches{'Microsoft.Authorization/roleAssignments/write'})) OR (@Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {$ALLOWED})) AND ((!(ActionMatches{'Microsoft.Authorization/roleAssignments/delete'})) OR (@Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {$ALLOWED}))"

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

if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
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
    echo "Do the clicks below by hand once that is settled."
    exit 1
  fi
  policies=$(gh api "repos/$REPO/environments/$DEPLOY_ENV/deployment-branch-policies" --jq '.branch_policies[].name')
  if ! printf '%s\n' "$policies" | grep -qx main; then
    gh api -X POST "repos/$REPO/environments/$DEPLOY_ENV/deployment-branch-policies" -f name=main -f type=branch >/dev/null
  fi
  echo "deployment branches: main only"
  gh variable set AZURE_CLIENT_ID --env "$DEPLOY_ENV" --repo "$REPO" --body "$APP_ID"
  gh variable set AZURE_TENANT_ID --env "$DEPLOY_ENV" --repo "$REPO" --body "$TENANT_ID"
  gh variable set AZURE_SUBSCRIPTION_ID --env "$DEPLOY_ENV" --repo "$REPO" --body "$SUBSCRIPTION_ID"
  gh variable set SONOBOLT_REGISTRY_USER --env "$DEPLOY_ENV" --repo "$REPO" --body "$owner_login"
else
  say "No signed-in gh: do this once in the browser"
  cat <<EOF
GitHub > $REPO > Settings > Environments > New environment > name: $DEPLOY_ENV > Configure environment:
  - Required reviewers: tick, add yourself; leave "Prevent self-review" OFF (you approve your own runs).
    (If the box is missing, your plan does not offer it for a private repository; continue without it.)
  - Deployment branches and tags: "Selected branches and tags" > Add rule > main.
  - Environment variables > Add variable, four times:
      AZURE_CLIENT_ID        = $APP_ID
      AZURE_TENANT_ID        = $TENANT_ID
      AZURE_SUBSCRIPTION_ID  = $SUBSCRIPTION_ID
      SONOBOLT_REGISTRY_USER = ${REPO%%/*}
EOF
fi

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
