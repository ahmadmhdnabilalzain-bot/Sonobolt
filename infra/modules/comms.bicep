// Communication Services (data location UAE) linked to the EXISTING email domain. The Email Communication Service
// sonobolt-email and its domain notify.sonobolt.com were created by the owner: they are adopted, never created.
param emailServiceName string
param emailDomainName string
@description('Linking needs a verified domain. Deploy with false while verification is pending, then true.')
param linkEmailDomain bool
param dataLocation string

resource emailService 'Microsoft.Communication/emailServices@2023-04-01' existing = {
  name: emailServiceName
}

resource emailDomain 'Microsoft.Communication/emailServices/domains@2023-04-01' existing = {
  parent: emailService
  name: emailDomainName
}

resource comms 'Microsoft.Communication/communicationServices@2023-04-01' = {
  name: 'sonobolt-comms'
  location: 'global'
  properties: {
    dataLocation: dataLocation
    linkedDomains: linkEmailDomain ? [emailDomain.id] : []
  }
}

output communicationServicesName string = comms.name
