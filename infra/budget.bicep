// Monthly cost budget of the whole subscription. Deployed on its own, apart from main.bicep, because it needs no secret and
// no image. LIVE since 10 Nov 2026. Deploy it with infra/deploy-budget.sh, not az directly: see startDate below.
// A budget ALERTS; it does not stop or limit spending (docs/DEPLOY-FIRST.md, "The budget").
targetScope = 'subscription'

@minValue(1)
@description('US dollars per month. The owner set US$50 on 10 Nov 2026.')
param amount int = 50

@description('Where the alert emails go.')
param contactEmails array = ['management@quotesdone.com']

// Azure's rules for startDate: the first of a month; a past date only inside the current period (this month); and an
// existing budget's start date cannot be changed (Terraform's azurerm marks it "forces a new budget"). So the default is
// the first of the current month, right for a NEW budget in any month, and infra/deploy-budget.sh passes the live budget's
// own start date on a redeploy (2026-11-01 for the budget created on 10 Nov 2026).
@description('First day of a month (yyyy-MM-dd). New budget: leave the default. Redeploy: the existing budget\'s start date.')
param startDate string = utcNow('yyyy-MM-01')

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
