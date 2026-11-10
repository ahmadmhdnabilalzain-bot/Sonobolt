// The web app (with its clamd sidecar) and the three cron jobs. Nothing here calls the web app: the jobs share the
// records share and the same image, so the web app can sleep (OPS-PER-USE, "Why the web app must be allowed to sleep").
param location string
param environmentId string
param storageName string

param webImage string
param webCustomDomains array
param clamdImage string
param registryUsername string = ''
@secure()
param registryPassword string = ''

param webIdentity object // { id, clientId }
param tickIdentity object
param backupIdentity object

param publicUrl string
param gpuProvider string
param emailDomainName string
param audioAccountName string
param audioContainerName string
param modelsContainerName string
param backupAccountName string
param backupContainerName string
@description('Public key (not a secret) the backup job encrypts to; the private key stays offline with the owner. Empty: no backup job.')
param backupAgeRecipient string
param backupCommand array
param ownerSettings object

@secure()
param smtpUser string
@secure()
param smtpPassword string
@secure()
param stripeSecretKey string
@secure()
param stripeWebhookSecret string
@secure()
param adminToken string
@secure()
param ipSalt string
@secure()
param workerReceiptKey string

// ---- sizes. Consumption allows 2.0 vCPU / 4.0 GiB in total per replica; clamd needs about 3 GiB (ClamAV's guide).
var webCpu = json('1.0')
var webMemory = '1Gi'
var clamdCpu = json('1.0')
var clamdMemory = '3Gi'
var tickCpu = json('0.25')
var tickMemory = '0.5Gi'
var backupCpu = json('0.5')
var backupMemory = '1Gi'
var freshclamCpu = json('1.5') // freshclam loads the downloaded databases to test them: same memory need as clamd
var freshclamMemory = '3Gi'

// ---- secrets (Container Apps secrets, values supplied at deploy time; never in Git)
var registrySecrets = empty(registryPassword) ? [] : [{ name: 'registry-password', value: registryPassword }]
var registries = empty(registryPassword) ? [] : [{ server: 'ghcr.io', username: registryUsername, passwordSecretRef: 'registry-password' }]
var appSecrets = concat([
  { name: 'smtp-user', value: smtpUser }
  { name: 'smtp-password', value: smtpPassword }
  { name: 'stripe-secret-key', value: stripeSecretKey }
  { name: 'stripe-webhook-secret', value: stripeWebhookSecret }
  { name: 'admin-token', value: adminToken }
  { name: 'ip-salt', value: ipSalt }
  { name: 'worker-receipt-key', value: workerReceiptKey }
], registrySecrets)

// ---- environment variables: names only for secrets (secretRef), values for everything that is not secret
var secretEnv = [
  { name: 'DJAI_SMTP_USER', secretRef: 'smtp-user' }
  { name: 'DJAI_SMTP_PASSWORD', secretRef: 'smtp-password' }
  { name: 'DJAI_STRIPE_SECRET_KEY', secretRef: 'stripe-secret-key' }
  { name: 'DJAI_STRIPE_WEBHOOK_SECRET', secretRef: 'stripe-webhook-secret' }
  { name: 'DJAI_ADMIN_TOKEN', secretRef: 'admin-token' }
  { name: 'DJAI_IP_SALT', secretRef: 'ip-salt' }
  { name: 'DJAI_WORKER_RECEIPT_KEY', secretRef: 'worker-receipt-key' }
]
// The tick job gets only what it uses: SMTP (mail retry, the daily audit's anchor email) and the Stripe key
// (cleanup_expired calls payments.sweep(), which reconciles holds and refunds). It does not verify webhooks, serve
// admin routes, hash client addresses or verify worker receipts, so it gets no webhook secret, admin token, IP salt or receipt key.
var tickSecretNames = ['smtp-user', 'smtp-password', 'stripe-secret-key']
var tickSecrets = filter(appSecrets, s => contains(tickSecretNames, s.name))
var tickSecretEnv = filter(secretEnv, e => contains(tickSecretNames, e.secretRef))
var ownerEnv =map(filter(items(ownerSettings), s => !empty(s.value)), s => { name: s.key, value: string(s.value) })
var sharedEnv = concat([
  { name: 'DJAI_DATA', value: '/data/djai' }
  { name: 'DJAI_PUBLIC_URL', value: publicUrl }
  { name: 'DJAI_SMTP_HOST', value: 'smtp.azurecomm.net' }
  { name: 'DJAI_SMTP_PORT', value: '587' }
  { name: 'DJAI_MAIL_FROM', value: 'noreply@${emailDomainName}' }
  { name: 'DJAI_MAIL_REPLY_TO', value: 'support@sonobolt.com' }
  { name: 'DJAI_EMAIL_PROVIDER', value: 'Microsoft (Azure Communication Services)' }
  { name: 'DJAI_EMAIL_PROVIDER_COUNTRY', value: 'United Arab Emirates' }
  { name: 'DJAI_BLOB_ACCOUNT', value: audioAccountName }
  { name: 'DJAI_BLOB_CONTAINER_AUDIO', value: audioContainerName }
  { name: 'DJAI_BLOB_CONTAINER_MODELS', value: modelsContainerName }
  { name: 'DJAI_GPU_PROVIDER', value: gpuProvider }
], ownerEnv)

// ---- clamd sidecar. Config follows deploy/README (clamd.conf row); signatures come from the share, which the
// freshclam job fills. SelfCheck 0: no reload while awake (the replica sleeps and restarts with fresh signatures).
var clamdConf = join([
  'User clamav'
  'Foreground yes'
  'DatabaseDirectory /var/lib/clamav'
  'TCPSocket 3310'
  'TCPAddr 127.0.0.1'
  'StreamMaxLength 200M'
  'MaxFileSize 200M'
  'MaxScanSize 400M'
  'AlertExceedsMax yes'
  'ScanArchive no'
  'MaxThreads 12'
  'ReadTimeout 120'
  'SelfCheck 0'
], '\n')

var volumes = [{ name: 'data', storageType: 'AzureFile', storageName: storageName }]
var dataMount = [{ volumeName: 'data', mountPath: '/data' }]
var clamavMount = [{ volumeName: 'data', mountPath: '/var/lib/clamav', subPath: 'clamav' }]

resource web 'Microsoft.App/containerApps@2025-01-01' = {
  name: 'sonobolt-web'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${webIdentity.id}': {} } }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8000
        transport: 'auto'
        allowInsecure: false
        traffic: [{ latestRevision: true, weight: 100 }]
        customDomains: webCustomDomains
      }
      secrets: appSecrets
      registries: registries
    }
    template: {
      containers: [
        {
          name: 'web'
          image: webImage
          resources: { cpu: webCpu, memory: webMemory }
          env: concat(sharedEnv, secretEnv, [
            { name: 'AZURE_CLIENT_ID', value: webIdentity.clientId }
            { name: 'DJAI_CLAMD', value: '127.0.0.1:3310' }
            { name: 'DJAI_TRUST_PROXY', value: '1' }
          ])
          volumeMounts: dataMount
          probes: [
            { type: 'Startup', httpGet: { path: '/health', port: 8000 }, periodSeconds: 15, failureThreshold: 10 }
            { type: 'Liveness', httpGet: { path: '/health', port: 8000 }, periodSeconds: 30, failureThreshold: 5 }
          ]
        }
        {
          name: 'clamd'
          image: clamdImage
          command: ['/bin/sh', '-c']
          // On the first deploy the share has no signatures (sonobolt-freshclam fills it after the deployment) and clamd would
          // crash-loop, which can fail the deployment's revision. So it waits for main and daily, then starts.
          args: ['until ls /var/lib/clamav/main.c* /var/lib/clamav/daily.c* >/dev/null 2>&1; do sleep 15; done; printf \'%s\\n\' "$CLAMD_CONF" > /tmp/clamd.conf && exec clamd --config-file=/tmp/clamd.conf']
          env: [{ name: 'CLAMD_CONF', value: clamdConf }]
          resources: { cpu: clamdCpu, memory: clamdMemory }
          volumeMounts: clamavMount
          // No probe on clamd: a probe would hold the whole replica "not ready" for its 30-60 s signature load, and every
          // visitor would wait for it. The app retries the connection to clamd for up to 90 s by itself (avscan.py).
          // While clamd waits for signatures (first deploy only) uploads fail; the deploy script runs freshclam then.
        }
      ]
      // min 0 / max 1; cooldownPeriod and the HTTP scale rule are left at their defaults (300 s, default HTTP scaler)
      scale: { minReplicas: 0, maxReplicas: 1 }
      volumes: volumes
    }
  }
}

// ---- cron jobs. replicaTimeout stays under the interval, so two runs never overlap.
resource tick 'Microsoft.App/jobs@2025-01-01' = {
  name: 'sonobolt-tick'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${tickIdentity.id}': {} } }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Schedule'
      scheduleTriggerConfig: { cronExpression: '*/10 * * * *', parallelism: 1, replicaCompletionCount: 1 }
      replicaTimeout: 540
      replicaRetryLimit: 0
      secrets: concat(tickSecrets, registrySecrets)
      registries: registries
    }
    template: {
      containers: [
        {
          name: 'tick'
          image: webImage
          command: ['python', '-m', 'djai.lean.web.tick']
          resources: { cpu: tickCpu, memory: tickMemory }
          env: concat(sharedEnv, tickSecretEnv, [{ name: 'AZURE_CLIENT_ID', value: tickIdentity.clientId }])
          volumeMounts: dataMount
        }
      ]
      volumes: volumes
    }
  }
}

// Created only once the owner has set the age recipient (main.bicep backupAgeRecipient): a backup job without a key
// could not encrypt, and an unencrypted backup is never written. Until then there are no backups (deploy summary).
resource backup 'Microsoft.App/jobs@2025-01-01' = if (!empty(backupAgeRecipient)) {
  name: 'sonobolt-backup'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${backupIdentity.id}': {} } }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Schedule'
      scheduleTriggerConfig: { cronExpression: '30 2 * * *', parallelism: 1, replicaCompletionCount: 1 }
      replicaTimeout: 1800
      replicaRetryLimit: 1
      registries: registries
      secrets: registrySecrets
    }
    template: {
      containers: [
        {
          name: 'backup'
          image: webImage
          command: backupCommand
          resources: { cpu: backupCpu, memory: backupMemory }
          env: [
            { name: 'DJAI_DATA', value: '/data/djai' }
            { name: 'AZURE_CLIENT_ID', value: backupIdentity.clientId }
            { name: 'DJAI_BACKUP_ACCOUNT', value: backupAccountName }
            { name: 'DJAI_BACKUP_CONTAINER', value: backupContainerName }
            { name: 'DJAI_BACKUP_AGE_RECIPIENT', value: backupAgeRecipient }
            { name: 'DJAI_BACKUP_KEEP', value: '14' }
          ]
          volumeMounts: dataMount
        }
      ]
      volumes: volumes
    }
  }
}

resource freshclam 'Microsoft.App/jobs@2025-01-01' = {
  name: 'sonobolt-freshclam'
  location: location
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Schedule'
      scheduleTriggerConfig: { cronExpression: '17 3 * * *', parallelism: 1, replicaCompletionCount: 1 }
      replicaTimeout: 900
      replicaRetryLimit: 1
    }
    template: {
      containers: [
        {
          name: 'freshclam'
          image: clamdImage // the ClamAV image carries freshclam, at the same version as the clamd that reads the files
          command: ['/bin/sh', '-c']
          args: ['freshclam --stdout --datadir=/var/lib/clamav']
          resources: { cpu: freshclamCpu, memory: freshclamMemory }
          volumeMounts: clamavMount
        }
      ]
      volumes: volumes
    }
  }
}

output webFqdn string = web.properties.configuration.ingress.fqdn
