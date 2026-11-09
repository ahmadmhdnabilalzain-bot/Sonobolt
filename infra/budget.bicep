// Monthly cost budget of the whole subscription. Deployed on its own, before and apart from main.bicep, because it needs no
// secret and no image: az deployment sub create --location uaenorth --name sonobolt-budget --template-file infra/budget.bicep
// A budget ALERTS; it does not stop or limit spending (docs/DEPLOY-FIRST.md, "The budget").
targetScope = 'subscription'

@minValue(1)
@description('US dollars per month. The owner set US$50 on 10 Nov 2026.')
param amount int = 50

@description('Where the alert emails go.')
param contactEmails array = ['management@quotesdone.com']

@description('First day of a month, UTC. A budget cannot start in the past before the current month.')
param startDate string = '2026-11-01'

resource monthly 'Microsoft.Consumption/budgets@2023-05-01' = {
  name: 'sonobolt-subscription-monthly'
  properties: {
    category: 'Cost'
    amount: amount
    timeGrain: 'Monthly'
    timePeriod: { startDate: startDate }
    notifications: {
      actual80: {
        enabled: true
        operator: 'GreaterThan'
        threshold: 80
        thresholdType: 'Actual'
        contactEmails: contactEmails
      }
      forecast100: {
        enabled: true
        operator: 'GreaterThan'
        threshold: 100
        thresholdType: 'Forecasted'
        contactEmails: contactEmails
      }
    }
  }
}

output budgetId string = monthly.id
