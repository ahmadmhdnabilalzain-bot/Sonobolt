// One managed identity per workload, so each gets only the roles it needs (storage.bicep assigns them).
param location string

resource web 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'sonobolt-id-web'
  location: location
}

resource tick 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'sonobolt-id-tick'
  location: location
}

resource backup 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'sonobolt-id-backup'
  location: location
}

output web object = { id: web.id, principalId: web.properties.principalId, clientId: web.properties.clientId }
output tick object = { id: tick.id, principalId: tick.properties.principalId, clientId: tick.properties.clientId }
output backup object = { id: backup.id, principalId: backup.properties.principalId, clientId: backup.properties.clientId }
