// Sonobolt on Azure, UAE North, pay per use. Part A of docs/OPS-PER-USE.md. Nothing here is deployed by CI.
//
// Scope is the subscription so that the resource group can be ADOPTED as `existing`: a missing group fails the
// deployment instead of being created. The same holds for the Email Communication Service and its domain
// (modules/comms.bicep). Everything else is created inside the group sonobolt-uae.
// The budget sonobolt-monthly lives on the billing account (AzureSignup): this template does not reference, create
// or change it, and ARM does not check it. infra/tests/check_template.py fails if a budget is ever created here.
// The US$50 subscription budget is the separate file infra/budget.bicep (docs/DEPLOY-FIRST.md).
targetScope = 'subscription'

// ---- adopted, never created
resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' existing = {
  name: 'sonobolt-uae'
}

var emailServiceName = 'sonobolt-email'
var emailDomainName = 'notify.sonobolt.com'

// ---- parameters supplied at deploy time (main.bicepparam reads them from environment variables)
@description('UAE North only: customer audio never leaves the UAE.')
@allowed(['uaenorth'])
param location string = 'uaenorth'

@minLength(1)
@description('The app image, for example ghcr.io/ahmadmhdnabilalzain-bot/djai-engine@sha256:... (a digest, not a moving tag).')
param webImage string

// clamav/clamav 1.4_base (no bundled signatures), multi-arch index digest read from Docker Hub on 9 Nov 2026.
// Docker Hub limits anonymous pulls per IP; mirroring this image to ghcr.io is a part D task.
@description('ClamAV image for the clamd sidecar and the freshclam job, by digest.')
param clamdImage string = 'docker.io/clamav/clamav@sha256:109477fb9dedf7b4542d0fc7be7f8ef73a55d9d731e9568821347825219407aa'

@description('GitHub container registry login, only if the image is private.')
param registryUsername string = ''
@secure()
param registryPassword string = ''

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

@minLength(1)
@description('The age PUBLIC key the nightly backup encrypts to. The private key stays offline with the owner.')
param backupAgeRecipient string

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

// Deploy-time guard: Bicep has no fail(). For an image without "@sha256:", indexOf is -1 and substring rejects a negative
// start index, so ARM stops the deployment (and the what-if) while evaluating the module name below, before anything is
// created. The error names webDigest or clamdDigest: that image is not pinned by digest.
var webDigest = substring(webImage, indexOf(webImage, '@sha256:'))
var clamdDigest = substring(clamdImage, indexOf(clamdImage, '@sha256:'))

module identities 'modules/identities.bicep' = {
  name: 'identities'
  scope: rg
  params: { location: location }
}

module storage 'modules/storage.bicep' = {
  name: 'storage'
  scope: rg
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
    modelsUploaderPrincipalId: modelsUploaderPrincipalId
  }
}

module platform 'modules/platform.bicep' = {
  name: 'platform'
  scope: rg
  params: {
    location: location
    recordsAccountName: storage.outputs.recordsAccountName
    shareName: storage.outputs.shareName
  }
}

module comms 'modules/comms.bicep' = {
  name: 'comms'
  scope: rg
  params: {
    emailServiceName: emailServiceName
    emailDomainName: emailDomainName
    linkEmailDomain: linkEmailDomain
    dataLocation: commsDataLocation
  }
}

module apps 'modules/apps.bicep' = {
  name: 'apps-${uniqueString(webDigest, clamdDigest)}'
  scope: rg
  params: {
    location: location
    environmentId: platform.outputs.environmentId
    storageName: platform.outputs.storageName
    webImage: webImage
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

output adoptedResourceGroup string = rg.name
output webFqdn string = apps.outputs.webFqdn
output audioAccount string = storage.outputs.audioAccountName
output backupAccount string = storage.outputs.backupAccountName
output recordsAccount string = storage.outputs.recordsAccountName
output communicationServices string = comms.outputs.communicationServicesName
