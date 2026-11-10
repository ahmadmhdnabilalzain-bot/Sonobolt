// Sonobolt on Azure, UAE North, pay per use. Part A of docs/OPS-PER-USE.md. Nothing here is deployed by CI.
//
// Scope is the resource group sonobolt-uae, which is ADOPTED: `az deployment group create -g sonobolt-uae` fails if the
// group is missing (nothing creates it), and the guard below stops a deployment into any other group. Resource-group
// scope also means the deploy identity of .github/workflows/azure-deploy.yml needs roles on this group only
// (infra/setup-github-oidc.sh). The Email Communication Service and its domain are adopted too (modules/comms.bicep).
// The one budget (US$50, subscription scope) is the separate file infra/budget.bicep (docs/DEPLOY-FIRST.md). This template
// does not create it; infra/tests/check_template.py fails if a budget is ever created here.
targetScope = 'resourceGroup'

// ---- adopted, never created
var adoptedGroup = 'sonobolt-uae'
// Deploy-time guard, the same trick as webDigest below: in any other group indexOf is -1, substring rejects it, and ARM
// stops the what-if and the deployment at the identities module name, before anything is created (error names groupGuard).
var groupGuard = substring(resourceGroup().name, indexOf('|${adoptedGroup}|', '|${resourceGroup().name}|'))

var emailServiceName = 'sonobolt-email'
var emailDomainName = 'notify.sonobolt.com'

// ---- parameters supplied at deploy time (main.bicepparam reads them from environment variables)
@description('UAE North only: customer audio never leaves the UAE.')
@allowed(['uaenorth'])
param location string = 'uaenorth'

@minLength(1)
@description('The app image, for example ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web@sha256:... (a digest, not a moving tag).')
param webImage string

// clamav/clamav 1.4_base (no bundled signatures), multi-arch index digest read from Docker Hub on 9 Nov 2026.
// Docker Hub limits anonymous pulls per IP; mirroring this image to ghcr.io is a part D task.
@description('ClamAV image for the clamd sidecar and the freshclam job, by digest.')
param clamdImage string = 'docker.io/clamav/clamav@sha256:109477fb9dedf7b4542d0fc7be7f8ef73a55d9d731e9568821347825219407aa'

@description('GitHub container registry login, only if the image is private.')
param registryUsername string = ''
@secure()
param registryPassword string = ''

// A full deploy PUTs the whole app: a hostname bound by `az containerapp hostname bind` and missing here would be unbound.
// infra/azure-deploy.sh reads the live app's list into SONOBOLT_WEB_CUSTOM_DOMAINS before every full deploy.
@description('Custom domains already bound to sonobolt-web: [{ name, certificateId, bindingType }], as the live app lists them.')
param webCustomDomains array = []

@minLength(9)
@description('The https URL customers see, for example https://app.sonobolt.com (the custom domain is bound by the owner afterwards).')
param publicUrl string

@allowed(['azure', 'aws', 'runpod'])
@description('DJAI_GPU_PROVIDER. Production refuses runpod unless the privacy documents name it; Gate 0 decides azure or aws.')
param gpuProvider string = 'azure'

@description('Origins allowed to upload blocks straight to the audio container.')
param uploadOrigins array = ['https://sonobolt.com', 'https://www.sonobolt.com']

@description('Set false for the first deploy while notify.sonobolt.com is still being verified, then true.')
param linkEmailDomain bool = true

@description('Data location of Communication Services; must match the Email Communication Service (UAE).')
param commsDataLocation string = 'UAE'

@description('The age PUBLIC key (age1...) the nightly backup encrypts to; the private key stays offline with the owner. Empty: the backup job and its write role are not created (backups OFF; the deploy summary says so), for the first deploy before the owner has made the key.')
param backupAgeRecipient string = ''

@description('Entry point of the nightly backup (part D, tools/ops). It reads /data and writes age-encrypted archives to the backup container.')
param backupCommand array = ['python', '-m', 'tools.ops.backup_job']

@description('Optional: object id of whoever uploads the model weights (Storage Blob Data Contributor on that container only).')
param modelsUploaderPrincipalId string = ''

@description('Non-secret owner facts as environment variables (DJAI_OPERATOR_ADDRESS, DJAI_HOSTING_PROVIDER, ...). Empty values are left out.')
param ownerSettings object = {}

@secure()
@minLength(1)
param smtpUser string
@secure()
@minLength(1)
param smtpPassword string
@secure()
@minLength(1)
param stripeSecretKey string
@secure()
@minLength(1)
param stripeWebhookSecret string
@secure()
@minLength(32)
param adminToken string
@secure()
@minLength(1)
param ipSalt string
@secure()
@minLength(1)
param workerReceiptKey string

// ---- names shared with parts B, C and D (OPS-PER-USE "What the code must change")
var audioContainerName = 'audio'
var modelsContainerName = 'model-weights'
var backupContainerName = 'records-backup'
var shareName = 'data'
var backupEnabled = !empty(backupAgeRecipient)

// Deploy-time guard: Bicep has no fail(). For an image without "@sha256:", indexOf is -1 and substring rejects a negative
// start index, so ARM stops the deployment (and the what-if) while evaluating the module name below, before anything is
// created. The error names webDigest or clamdDigest: that image is not pinned by digest.
var webDigest = substring(webImage, indexOf(webImage, '@sha256:'))
var clamdDigest = substring(clamdImage, indexOf(clamdImage, '@sha256:'))

module identities 'modules/identities.bicep' = {
  name: 'identities-${groupGuard}'
  params: { location: location }
}

module storage 'modules/storage.bicep' = {
  name: 'storage'
  params: {
    location: location
    audioContainerName: audioContainerName
    modelsContainerName: modelsContainerName
    backupContainerName: backupContainerName
    shareName: shareName
    uploadOrigins: uploadOrigins
    webPrincipalId: identities.outputs.web.principalId
    tickPrincipalId: identities.outputs.tick.principalId
    backupPrincipalId: identities.outputs.backup.principalId
    backupEnabled: backupEnabled
    modelsUploaderPrincipalId: modelsUploaderPrincipalId
  }
}

module platform 'modules/platform.bicep' = {
  name: 'platform'
  params: {
    location: location
    recordsAccountName: storage.outputs.recordsAccountName
    shareName: storage.outputs.shareName
  }
}

module comms 'modules/comms.bicep' = {
  name: 'comms'
  params: {
    emailServiceName: emailServiceName
    emailDomainName: emailDomainName
    linkEmailDomain: linkEmailDomain
    dataLocation: commsDataLocation
  }
}

module apps 'modules/apps.bicep' = {
  name: 'apps-${uniqueString(webDigest, clamdDigest)}'
  params: {
    location: location
    environmentId: platform.outputs.environmentId
    storageName: platform.outputs.storageName
    webImage: webImage
    webCustomDomains: webCustomDomains
    clamdImage: clamdImage
    registryUsername: registryUsername
    registryPassword: registryPassword
    webIdentity: identities.outputs.web
    tickIdentity: identities.outputs.tick
    backupIdentity: identities.outputs.backup
    publicUrl: publicUrl
    gpuProvider: gpuProvider
    emailDomainName: emailDomainName
    audioAccountName: storage.outputs.audioAccountName
    audioContainerName: audioContainerName
    modelsContainerName: modelsContainerName
    backupAccountName: storage.outputs.backupAccountName
    backupContainerName: backupContainerName
    backupAgeRecipient: backupAgeRecipient
    backupCommand: backupCommand
    ownerSettings: ownerSettings
    smtpUser: smtpUser
    smtpPassword: smtpPassword
    stripeSecretKey: stripeSecretKey
    stripeWebhookSecret: stripeWebhookSecret
    adminToken: adminToken
    ipSalt: ipSalt
    workerReceiptKey: workerReceiptKey
  }
}

output adoptedResourceGroup string = resourceGroup().name
output webFqdn string = apps.outputs.webFqdn
output audioAccount string = storage.outputs.audioAccountName
output backupAccount string = storage.outputs.backupAccountName
output recordsAccount string = storage.outputs.recordsAccountName
output communicationServices string = comms.outputs.communicationServicesName
