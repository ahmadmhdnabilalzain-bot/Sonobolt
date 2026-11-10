#!/usr/bin/env python3
"""Offline checks on the compiled template (no Azure login). Usage:

    az bicep build --file infra/main.bicep --stdout | python3 infra/tests/check_template.py
    az bicep build --file infra/budget.bicep --stdout | python3 infra/tests/check_template.py budget
    python3 infra/tests/check_template.py workflow .github/workflows/azure-deploy.yml

Fails (exit 1) when the definition drifts from docs/OPS-PER-USE.md: something adopted would be created, the audio
store is not write-once / soft-delete free, a secret is written as a literal, or the web app is sized or scaled wrongly;
and when the deploy workflow loses one of its guards (manual dispatch only, main only, environment, pinned login).
The compiled template lists resources without symbolic names, so each is found by type and by a fragment of its name.
Conditional resources stay in the compiled template (with a `condition`); section 2a says which may be conditional.
"""
import json
import pathlib
import re
import sys

STORAGE = "Microsoft.Storage/storageAccounts"


def walk(template, found):
    for r in template.get("resources", []):
        found.append((r, template))
        if r.get("type") == "Microsoft.Resources/deployments" and r.get("properties", {}).get("template"):
            walk(r["properties"]["template"], found)


def resolve(tpl, v):
    """Turn [variables('x')] and [json('1.5')] into literals; leave other expressions alone."""
    if isinstance(v, str):
        m = re.fullmatch(r"\[variables\('(\w+)'\)\]", v)
        if m:
            return resolve(tpl, tpl.get("variables", {}).get(m.group(1)))
        m = re.fullmatch(r"\[json\('([\d.]+)'\)\]", v)
        if m:
            return float(m.group(1))
        return v
    if isinstance(v, list):
        return [resolve(tpl, x) for x in v]
    if isinstance(v, dict):
        return {k: resolve(tpl, x) for k, x in v.items()}
    return v


def check_budget(template):
    """budget.bicep: one US$50 monthly budget, alerts to management@quotesdone.com at 80% actual and 100% forecast."""
    budgets = [r for r in template.get("resources", []) if r.get("type") == "Microsoft.Consumption/budgets"]
    errors = [] if len(budgets) == 1 else [f"expected exactly one budget, found {len(budgets)}"]
    if budgets:
        p = budgets[0]["properties"]

        def default(name):
            return template["parameters"][name]["defaultValue"]

        if default("amount") != 50 or p.get("timeGrain") != "Monthly":
            errors.append("the budget must be US$50 per month")
        if default("contactEmails") != ["management@quotesdone.com"]:
            errors.append("budget alerts must go to management@quotesdone.com")
        got = {(n["thresholdType"], n["threshold"]) for n in p["notifications"].values() if n.get("enabled")}
        if got != {("Actual", 80), ("Forecasted", 100)}:
            errors.append(f"budget alerts must be 80% actual and 100% forecast, are {sorted(got)}")
        # A fixed date breaks a new budget in a later month; a changed date breaks the redeploy (deploy-budget.sh).
        if default("startDate") != "[utcNow('yyyy-MM-01')]":
            errors.append(f"budget startDate must default to the first of the current month, is {default('startDate')}")
    return errors


def check_workflow(path):
    """azure-deploy.yml: the guards that keep production out of reach of a push, a pull request or another branch."""
    import yaml  # only this mode needs PyYAML

    wf = yaml.safe_load(pathlib.Path(path).read_text(encoding="utf-8"))
    on = wf.get("on", wf.get(True))  # YAML 1.1 reads the key `on` as True
    errors = []

    def need(cond, msg):
        if not cond:
            errors.append(msg)

    need(isinstance(on, dict) and set(on) == {"workflow_dispatch"}, f"the only trigger must be workflow_dispatch, is {list(on or [])}")
    need(wf.get("permissions") == {"id-token": "write", "contents": "read"}, f"permissions changed: {wf.get('permissions')}")
    need(wf.get("concurrency", {}).get("cancel-in-progress") is False, "a deployment must never be cancelled half way")
    for name, job in wf.get("jobs", {}).items():
        need(job.get("environment") == "azure-production", f"{name}: must run in the environment azure-production")
        need(job.get("if") == "github.ref == 'refs/heads/main'", f"{name}: must be limited to refs/heads/main")
        need(job.get("timeout-minutes"), f"{name}: needs a timeout")
        for step in job.get("steps", []):
            uses = step.get("uses", "")
            need(not uses or re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", uses), f"{name}: action not pinned by commit: {uses}")
            run = step.get("run", "")
            need("${{" not in run, f"{name}: an expression inside a script (pass it through env): {run[:60]}")
            need("set -x" not in run, f"{name}: set -x would print secret values")
        login = [s for s in job.get("steps", []) if s.get("uses", "").startswith("azure/login@")]
        need(len(login) == 1, f"{name}: expected one azure/login step")
        for s in login:
            w = s.get("with", {})
            need(set(w) == {"client-id", "tenant-id", "subscription-id"} and all("vars." in v for v in w.values()),
                 f"{name}: azure/login must use the three environment variables only (no secret): {w}")
    return errors


def main():
    if sys.argv[1:] == ["budget"]:
        errors = check_budget(json.load(sys.stdin))
        print("\n".join("FAIL: " + e for e in errors) if errors else "ok: budget")
        sys.exit(1 if errors else 0)
    if sys.argv[1:2] == ["workflow"]:
        errors = check_workflow(sys.argv[2])
        print("\n".join("FAIL: " + e for e in errors) if errors else "ok: deploy workflow guards")
        sys.exit(1 if errors else 0)
    template = json.load(sys.stdin)
    found = []
    walk(template, found)
    errors = []

    def need(cond, msg):
        if not cond:
            errors.append(msg)

    def get(rtype, name_has):
        """The one resource of this type whose name contains the fragment."""
        hits = [resolve(t, r) for r, t in found if r.get("type") == rtype and name_has in json.dumps(r.get("name"))]
        need(len(hits) == 1, f"expected exactly one {rtype} with '{name_has}' in its name, found {len(hits)}")
        return hits[0] if hits else {"properties": {}, "sku": {}}

    # 1. adopted, never created. Unreferenced `existing` resources are not in the compiled template, so adoption is
    # checked in the source, and creation is checked in the output. The group is adopted by being the deployment's own
    # group (resource-group scope; `az deployment group create` fails if it is missing), and the groupGuard stops a
    # deployment into any other group before anything is created.
    never = ("Microsoft.Resources/resourceGroups", "Microsoft.Consumption/budgets", "Microsoft.Communication/emailServices")
    for r, _ in found:
        need(not r.get("type", "").startswith(never), f"{r['type']} would be created; it must stay `existing`")
    need(template.get("$schema", "").endswith("/deploymentTemplate.json#"), "main.bicep must be resource-group scoped")
    variables = template.get("variables", {})
    need(variables.get("adoptedGroup") == "sonobolt-uae", "the adopted group must be sonobolt-uae")
    guard = variables.get("groupGuard", "")
    need("substring(resourceGroup().name, indexOf(" in guard and "adoptedGroup" in guard, f"groupGuard changed: {guard}")
    first = [r for r in template.get("resources", []) if "identities" in json.dumps(r.get("name"))]
    need(first and "groupGuard" in json.dumps(first[0]["name"]), "the identities module name must depend on groupGuard")
    need(all("resourceGroup" not in r and "subscriptionId" not in r for r in template.get("resources", [])),
         "a module is aimed at another group or subscription")
    root = pathlib.Path(__file__).resolve().parent.parent
    src = "\n".join(f.read_text(encoding="utf-8") for f in root.rglob("*.bicep") if f.name != "gpu-worker.bicep")
    for decl in (r"'Microsoft\.Communication/emailServices@[\d-]+' existing",
                 r"'Microsoft\.Communication/emailServices/domains@[\d-]+' existing"):
        need(re.search(decl, src), f"not declared `existing`: {decl}")

    # 2. audio store: write-once, no second copy, no soft delete
    audio = get(STORAGE, "sbaud")
    need(audio["properties"].get("allowSharedKeyAccess") is False, "audio: shared-key access must be off")
    need(audio["properties"].get("allowBlobPublicAccess") is False, "audio: public access must be off")
    need(audio["sku"].get("name") == "Standard_LRS", "audio: no geo-replication")
    backup = get(STORAGE, "sbbak")
    need(backup["properties"].get("allowSharedKeyAccess") is False, "backup: shared-key access must be off")
    need(backup["sku"].get("name") == "Standard_GRS", "backup: must be geo-redundant")
    for frag in ("sbaud", "sbbak"):
        b = get(STORAGE + "/blobServices", frag)["properties"]
        need(b.get("deleteRetentionPolicy", {}).get("enabled") is False, f"{frag}: blob soft delete must be off")
        need(b.get("containerDeleteRetentionPolicy", {}).get("enabled") is False, f"{frag}: container soft delete must be off")
        need(b.get("isVersioningEnabled") is False, f"{frag}: versioning must be off")
        need(b.get("changeFeed", {}).get("enabled") is False, f"{frag}: change feed must be off")
        need(b.get("restorePolicy", {}).get("enabled") is False, f"{frag}: point-in-time restore must be off")
    containers = [resolve(t, r) for r, t in found if r.get("type") == STORAGE + "/blobServices/containers"]
    need(len(containers) == 3, f"expected 3 blob containers, found {len(containers)}")
    for c in containers:
        need(c["properties"].get("publicAccess") == "None", "a blob container allows public access")
    rule = get(STORAGE + "/managementPolicies", "sbaud")["properties"].get("policy", {}).get("rules", [{}])[0]
    days = rule.get("definition", {}).get("actions", {}).get("baseBlob", {}).get("delete", {}).get("daysAfterCreationGreaterThan")
    need(days == 2, f"audio lifecycle backstop must delete after 2 days, is {days}")
    flt = rule.get("definition", {}).get("filters", {})
    need(flt.get("prefixMatch") == ["[format('{0}/', parameters('audioContainerName'))]"],
         f"audio lifecycle must match the audio container prefix only, is {flt.get('prefixMatch')}")
    need(flt.get("blobTypes") == ["blockBlob"], "audio lifecycle blob types changed")
    storage_call = get("Microsoft.Resources/deployments", "storage")["properties"]["parameters"]
    need(storage_call.get("audioContainerName", {}).get("value") == "audio", "the audio container must be named 'audio'")

    # 2a. what is conditional. Only two conditions are allowed: the models uploader's role (an optional object id) and
    # the nightly backup (job + its write role), which exist only once the owner has set the age PUBLIC key. Anything
    # else conditional fails, so no other resource can quietly drop out of a deploy.
    backup_on = "[not(empty(parameters('backupAgeRecipient')))]"
    need(variables.get("backupEnabled") == backup_on, f"backupEnabled must be !empty(backupAgeRecipient), is {variables.get('backupEnabled')}")
    recipient = template.get("parameters", {}).get("backupAgeRecipient", {})
    need("minLength" not in recipient and recipient.get("defaultValue") == "",
         "backupAgeRecipient must be optional (default '', no minLength): the first deploy runs without the key")
    storage_raw = [r for r in template.get("resources", []) if json.dumps(r.get("name")) == '"storage"']
    apps_raw = [r for r in template.get("resources", []) if "apps-" in json.dumps(r.get("name"))]
    need(storage_raw and storage_raw[0]["properties"]["parameters"].get("backupEnabled", {}).get("value") == "[variables('backupEnabled')]",
         "the storage module must get backupEnabled from main.bicep's backupEnabled")
    need(apps_raw and apps_raw[0]["properties"]["parameters"].get("backupAgeRecipient", {}).get("value") == "[parameters('backupAgeRecipient')]",
         "the apps module must get backupAgeRecipient from main.bicep's parameter")
    gate = {None: "always", "[parameters('backupEnabled')]": "backup", backup_on: "backup",
            "[not(empty(parameters('modelsUploaderPrincipalId')))]": "uploader"}
    gated = {}
    for r, _ in found:
        g = gate.get(r.get("condition"), "unknown")
        need(g != "unknown", f"{r['type']} has an unexpected condition {r.get('condition')}")
        gated.setdefault(g, []).append(r)
    by_backup = sorted((r["type"], r["name"]) for r in gated.get("backup", []))
    need([t for t, _ in by_backup] == ["Microsoft.App/jobs", "Microsoft.Authorization/roleAssignments"]
         and "sonobolt-backup" in json.dumps(by_backup) and "backupPrincipalId" in json.dumps(by_backup),
         f"only the backup job and the backup identity's write role may depend on the age recipient: {by_backup}")
    n_always = len(gated.get("always", []))
    n_backup = len(gated.get("backup", []))
    need(n_always == 30 and n_backup == 2 and len(gated.get("uploader", [])) == 1,
         f"expected 30 resources always, +2 with the backup key (job, role), +1 with the models uploader; "
         f"found {n_always}, {n_backup}, {len(gated.get('uploader', []))}")

    # 2b. roles: only the two blob roles, nothing broader
    allowed_roles = {"ba92f5b4-2d11-453d-a403-e96b0029c9fe", "db58b8e5-c6ad-4a2a-8342-4190687cbf4a"}
    roles = [resolve(t, r) for r, t in found if r.get("type") == "Microsoft.Authorization/roleAssignments"]
    need(len(roles) == 5, f"expected 5 role assignments in the template, found {len(roles)}")
    always_roles = [r for r in gated.get("always", []) if r.get("type") == "Microsoft.Authorization/roleAssignments"]
    need(len(always_roles) == 3, f"expected 3 unconditional role assignments (web x2, tick), found {len(always_roles)}")
    for r in roles:
        ids = set(re.findall(r"[0-9a-f]{8}-[0-9a-f-]{27}", json.dumps(r["properties"]["roleDefinitionId"])))
        need(ids and ids <= allowed_roles, f"role assignment outside the two blob roles: {ids}")

    # 3. the web app
    web = get("Microsoft.App/containerApps", "sonobolt-web")["properties"]
    scale = web.get("template", {}).get("scale", {})
    need(scale.get("minReplicas") == 0 and scale.get("maxReplicas") == 1, "web: min 0, max 1 replica")
    need("cooldownPeriod" not in scale and "rules" not in scale, "web: scale-down delay and rule stay at their defaults")
    ing = web.get("configuration", {}).get("ingress", {})
    need(ing.get("external") is True and ing.get("allowInsecure") is False, "web: external HTTPS ingress only")
    need("webCustomDomains" in json.dumps(ing.get("customDomains")), "web: ingress must keep the bound custom domains (webCustomDomains)")
    need("additionalPortMappings" not in ing and ing.get("targetPort") == 8000, "web: only port 8000 is exposed (clamd stays inside the replica)")
    cs = {c["name"]: c for c in web.get("template", {}).get("containers", [])}
    need(set(cs) == {"web", "clamd"}, "web: containers must be web + clamd")
    cpu = sum(float(c["resources"]["cpu"]) for c in cs.values())
    mem = sum(float(str(c["resources"]["memory"]).replace("Gi", "")) for c in cs.values())
    need((cpu, mem) == (2.0, 4.0), f"web: replica must be 2.0 vCPU / 4.0 GiB, is {cpu} / {mem}")

    # 4. the jobs: schedules, same image and share, never calling the web app
    web_image = cs.get("web", {}).get("image")
    for key, cron in (("tick", "*/10 * * * *"), ("backup", "30 2 * * *"), ("freshclam", "17 3 * * *")):
        j = get("Microsoft.App/jobs", "sonobolt-" + key)["properties"]
        conf = j.get("configuration", {})
        need(conf.get("triggerType") == "Schedule", f"{key}: must be a schedule job")
        need(conf.get("scheduleTriggerConfig", {}).get("cronExpression") == cron, f"{key}: schedule changed")
        jc = j.get("template", {}).get("containers", [{}])[0]
        need(key == "freshclam" or jc.get("image") == web_image, f"{key}: must use the web image")
        need(any(v.get("volumeName") == "data" for v in jc.get("volumeMounts", [])), f"{key}: must mount the records share")
        need("sonobolt-web" not in json.dumps(jc) and "fqdn" not in json.dumps(jc), f"{key}: must not reference the web app")

    # 4b. least privilege: the tick job gets three secrets only, and its secrets and env come from that list
    tick = get("Microsoft.App/jobs", "sonobolt-tick")["properties"]
    names = [t.get("variables", {}).get("tickSecretNames") for _, t in found if "tickSecretNames" in t.get("variables", {})]
    need(names and sorted(names[0]) == ["smtp-password", "smtp-user", "stripe-secret-key"], f"tick secrets changed: {names}")
    need("tickSecrets" in str(tick["configuration"].get("secrets")) and "appSecrets" not in str(tick["configuration"].get("secrets")),
         "tick: secrets must come from tickSecrets")
    need("tickSecretEnv" in json.dumps(tick["template"]["containers"][0].get("env")), "tick: env secrets must come from tickSecretEnv")

    # 4c. images must be pinned by digest: the guard that stops an unpinned deployment is in the template
    top = [t for _, t in found if "webDigest" in t.get("variables", {})]
    need(top, "the image digest guard (webDigest, clamdDigest) is missing")
    for v, p in (("webDigest", "webImage"), ("clamdDigest", "clamdImage")):
        expr = top[0]["variables"].get(v, "") if top else ""
        need("substring(" in expr and "indexOf(" in expr and "@sha256:" in expr and p in expr, f"{v}: guard changed: {expr}")
    apps_name = json.dumps(get("Microsoft.Resources/deployments", "apps")["name"])
    need("webDigest" in apps_name and "clamdDigest" in apps_name, "the apps module name must depend on the digest guard")

    # 5. no secret as a literal
    text = json.dumps([r for r, _ in found])
    for pat in (r"AccountKey=", r"rk_live", r"sk_live", r"whsec_", r"BEGIN [A-Z ]*PRIVATE KEY", r"SharedAccessSignature"):
        need(not re.search(pat, text), f"a literal secret matching {pat} is in the template")

    if errors:
        print("\n".join("FAIL: " + e for e in errors))
        sys.exit(1)
    print(f"ok: {len(found)} resources checked ({n_always} always; {n_always + n_backup} with the backup key; "
          f"+1 with the models uploader)")


if __name__ == "__main__":
    main()
