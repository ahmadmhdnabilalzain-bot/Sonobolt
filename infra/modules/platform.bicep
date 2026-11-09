// Container Apps environment (consumption only) plus the minimal log workspace and the records share link.
param location string
param recordsAccountName string
param shareName string

// Name of the environment storage definition that the web app and the jobs refer to.
var storageName = 'records'

resource records 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: recordsAccountName
}

// Logs: Container Apps writes console output (ids and counts only, no access log, see DELETION-PROOF 2.4) and
// system events. No request bodies exist in these tables; no storage or ingress diagnostics are switched on.
// The daily cap bounds the cost of a runaway log; 30 days is the shortest retention of this tier.
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'sonobolt-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    workspaceCapping: { dailyQuotaGb: json('0.1') }
  }
}

resource env 'Microsoft.App/managedEnvironments@2025-01-01' = {
  name: 'sonobolt-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
    workloadProfiles: [
      { name: 'Consumption', workloadProfileType: 'Consumption' }
    ]
    zoneRedundant: false
  }
}

resource recordsStorage 'Microsoft.App/managedEnvironments/storages@2025-01-01' = {
  parent: env
  name: storageName
  properties: {
    azureFile: {
      accountName: records.name
      accountKey: records.listKeys().keys[0].value
      shareName: shareName
      accessMode: 'ReadWrite'
    }
  }
}

output environmentId string = env.id
output storageName string = recordsStorage.name
