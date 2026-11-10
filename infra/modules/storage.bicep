// Three storage accounts. The audio account's settings are stated in full on purpose: Azure's portal defaults turn
// soft delete on (7 days), and ARM applies exactly what is written here on every deploy.
// infra/tests/check_template.py fails CI when any of them changes; infra/check-audio-store.sh checks the live account.
param location string
param audioContainerName string
param modelsContainerName string
param backupContainerName string
param shareName string
@description('Web origins allowed to PUT blocks straight to the audio container (browser upload, part B).')
param uploadOrigins array
param webPrincipalId string
param tickPrincipalId string
param backupPrincipalId string
@description('False while no age recipient is set: the backup job does not exist, so its identity gets no write role either.')
param backupEnabled bool
@description('Optional: who uploads the model weights (Storage Blob Data Contributor on the models container only).')
param modelsUploaderPrincipalId string = ''

var suffix = uniqueString(resourceGroup().id)
var audioBackstopDays = 2 // OPS-PER-USE: a lifecycle rule deletes any audio blob older than 2 days
var backupBackstopDays = 30 // the backup job keeps 14 copies itself; this only bounds a job that stopped running

var roleBlobDataContributor = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
var roleBlobDelegator = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'db58b8e5-c6ad-4a2a-8342-4190687cbf4a')

// ---- records: Azure Files share mounted at /data (JSON records, logs, ClamAV signatures). No audio ever.
resource records 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'sbrec${suffix}'
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    accessTier: 'Hot'
    allowBlobPublicAccess: false
    // The Container Apps SMB mount authenticates with the account key (managed-identity SMB is still preview).
    allowSharedKeyAccess: true
    allowCrossTenantReplication: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    publicNetworkAccess: 'Enabled'
  }
}

resource recordsFiles 'Microsoft.Storage/storageAccounts/fileServices@2023-05-01' = {
  parent: records
  name: 'default'
  properties: {
    // Protects against deleting the whole share by mistake. Deleting a file inside the share is not soft-deleted.
    shareDeleteRetentionPolicy: { enabled: true, days: 7 }
  }
}

resource share 'Microsoft.Storage/storageAccounts/fileServices/shares@2023-05-01' = {
  parent: recordsFiles
  name: shareName
  properties: {
    enabledProtocols: 'SMB'
    accessTier: 'TransactionOptimized'
    shareQuota: 50
  }
}

// ---- audio (and the public model weights, because DJAI_BLOB_ACCOUNT is one account for both containers)
resource audio 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'sbaud${suffix}'
  location: location
  sku: { name: 'Standard_LRS' } // no geo-replication: audio stays in UAE North
  kind: 'StorageV2'
  properties: {
    accessTier: 'Hot'
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false // only Entra tokens and user-delegation SAS: no account key exists to mint a wider link
    defaultToOAuthAuthentication: true
    allowCrossTenantReplication: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    publicNetworkAccess: 'Enabled' // browsers PUT blocks straight to it with a 15-minute SAS
  }
}

resource audioBlob 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: audio
  name: 'default'
  properties: {
    deleteRetentionPolicy: { enabled: false }
    containerDeleteRetentionPolicy: { enabled: false }
    isVersioningEnabled: false
    changeFeed: { enabled: false }
    restorePolicy: { enabled: false }
    lastAccessTimeTrackingPolicy: { enable: false }
    cors: {
      corsRules: [
        {
          allowedOrigins: uploadOrigins
          allowedMethods: ['PUT', 'OPTIONS']
          allowedHeaders: ['*']
          exposedHeaders: ['etag', 'x-ms-request-id']
          maxAgeInSeconds: 3600
        }
      ]
    }
  }
}

resource audioContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: audioBlob
  name: audioContainerName
  properties: { publicAccess: 'None' }
}

resource modelsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: audioBlob
  name: modelsContainerName
  properties: { publicAccess: 'None' }
}

resource audioPolicy 'Microsoft.Storage/storageAccounts/managementPolicies@2023-05-01' = {
  parent: audio
  name: 'default'
  properties: {
    policy: {
      rules: [
        {
          name: 'delete-audio-backstop'
          enabled: true
          type: 'Lifecycle'
          definition: {
            filters: { blobTypes: ['blockBlob'], prefixMatch: ['${audioContainerName}/'] }
            actions: { baseBlob: { delete: { daysAfterCreationGreaterThan: audioBackstopDays } } }
          }
        }
      ]
    }
  }
}

// ---- backup: age-encrypted records only, geo-redundant UAE North -> UAE Central
resource backup 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'sbbak${suffix}'
  location: location
  sku: { name: 'Standard_GRS' } // the pair of UAE North is UAE Central
  kind: 'StorageV2'
  properties: {
    accessTier: 'Hot'
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    defaultToOAuthAuthentication: true
    allowCrossTenantReplication: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    publicNetworkAccess: 'Enabled'
  }
}

resource backupBlob 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: backup
  name: 'default'
  properties: {
    // Privacy 7: a purged record must leave the backups within 14 days, so nothing is kept after deletion.
    deleteRetentionPolicy: { enabled: false }
    containerDeleteRetentionPolicy: { enabled: false }
    isVersioningEnabled: false
    changeFeed: { enabled: false }
    restorePolicy: { enabled: false }
  }
}

resource backupContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: backupBlob
  name: backupContainerName
  properties: { publicAccess: 'None' }
}

resource backupPolicy 'Microsoft.Storage/storageAccounts/managementPolicies@2023-05-01' = {
  parent: backup
  name: 'default'
  properties: {
    policy: {
      rules: [
        {
          name: 'delete-backup-backstop'
          enabled: true
          type: 'Lifecycle'
          definition: {
            filters: { blobTypes: ['blockBlob'], prefixMatch: ['${backupContainerName}/'] }
            actions: { baseBlob: { delete: { daysAfterCreationGreaterThan: backupBackstopDays } } }
          }
        }
      ]
    }
  }
}

// ---- least-privilege roles. Containers, not accounts, except the user-delegation key.
resource webAudio 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: audioContainer
  name: guid(audioContainer.id, webPrincipalId, roleBlobDataContributor)
  properties: { roleDefinitionId: roleBlobDataContributor, principalId: webPrincipalId, principalType: 'ServicePrincipal' }
}

resource webDelegator 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: audio
  name: guid(audio.id, webPrincipalId, roleBlobDelegator)
  properties: { roleDefinitionId: roleBlobDelegator, principalId: webPrincipalId, principalType: 'ServicePrincipal' }
}

resource tickAudio 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: audioContainer
  name: guid(audioContainer.id, tickPrincipalId, roleBlobDataContributor)
  properties: { roleDefinitionId: roleBlobDataContributor, principalId: tickPrincipalId, principalType: 'ServicePrincipal' }
}

resource backupWrite 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (backupEnabled) {
  scope: backupContainer
  name: guid(backupContainer.id, backupPrincipalId, roleBlobDataContributor)
  properties: { roleDefinitionId: roleBlobDataContributor, principalId: backupPrincipalId, principalType: 'ServicePrincipal' }
}

resource modelsUpload 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(modelsUploaderPrincipalId)) {
  scope: modelsContainer
  name: guid(modelsContainer.id, modelsUploaderPrincipalId, roleBlobDataContributor)
  // 'User': the owner. setup-github-oidc.sh lets the deploy identity assign roles to a service principal or a user only.
  properties: { roleDefinitionId: roleBlobDataContributor, principalId: modelsUploaderPrincipalId, principalType: 'User' }
}

output recordsAccountName string = records.name
output shareName string = share.name
output audioAccountName string = audio.name
output backupAccountName string = backup.name
