// Values come from environment variables of the shell that runs the deploy. No value is stored in Git.
// The secrets keep their length checks (main.bicep), so an unset one stops the what-if or the deployment.
using './main.bicep'

param webImage = readEnvironmentVariable('SONOBOLT_WEB_IMAGE', '')
param webCustomDomains = json(readEnvironmentVariable('SONOBOLT_WEB_CUSTOM_DOMAINS', '[]'))
param registryUsername = readEnvironmentVariable('SONOBOLT_REGISTRY_USER', '')
param registryPassword = readEnvironmentVariable('SONOBOLT_REGISTRY_TOKEN', '')
param publicUrl = readEnvironmentVariable('DJAI_PUBLIC_URL', '')
param backupAgeRecipient = readEnvironmentVariable('DJAI_BACKUP_AGE_RECIPIENT', '')
param modelsUploaderPrincipalId = readEnvironmentVariable('SONOBOLT_MODELS_UPLOADER_OBJECT_ID', '')

// secrets (Container Apps secrets, referenced by name from the app's environment)
param smtpUser = readEnvironmentVariable('DJAI_SMTP_USER', '')
param smtpPassword = readEnvironmentVariable('DJAI_SMTP_PASSWORD', '')
param stripeSecretKey = readEnvironmentVariable('DJAI_STRIPE_SECRET_KEY', '')
param stripeWebhookSecret = readEnvironmentVariable('DJAI_STRIPE_WEBHOOK_SECRET', '')
param adminToken = readEnvironmentVariable('DJAI_ADMIN_TOKEN', '')
param ipSalt = readEnvironmentVariable('DJAI_IP_SALT', '')
param workerReceiptKey = readEnvironmentVariable('DJAI_WORKER_RECEIPT_KEY', '')

// owner facts that are not secret (names only here; empty ones are left out of the app's environment)
param ownerSettings = {
  DJAI_OPERATOR_ADDRESS: readEnvironmentVariable('DJAI_OPERATOR_ADDRESS', '')
  DJAI_OPERATOR_ADDRESS_AR: readEnvironmentVariable('DJAI_OPERATOR_ADDRESS_AR', '')
  DJAI_HOSTING_PROVIDER: readEnvironmentVariable('DJAI_HOSTING_PROVIDER', '')
  DJAI_SERVER_COUNTRY: readEnvironmentVariable('DJAI_SERVER_COUNTRY', 'United Arab Emirates')
  DJAI_BEHIND_CLOUDFLARE: readEnvironmentVariable('DJAI_BEHIND_CLOUDFLARE', '')
  DJAI_GEOIP_DB: readEnvironmentVariable('DJAI_GEOIP_DB', '')
}
