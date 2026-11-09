// =====================================================================================================================
// NOT DEPLOYED. main.bicep does not reference this file, and it defines no resources.
// It records the parameters the GPU worker launcher (part C) will need once Gate 0 (docs/OPS-PER-USE.md) picks the
// provider. Per OPS-PER-USE the machine is created per order by the launcher and deleted when the order ends, so
// the standing infrastructure holds no GPU. Fill this module in only after Gate 0, and add its CI assertions.
// =====================================================================================================================
#disable-next-line no-unused-params
param provider string = 'azure' // azure | aws | runpod. Production refuses runpod unless the privacy documents name it.
#disable-next-line no-unused-params
param vmSize string = 'Standard_NV36ads_A10_v5' // candidate; Gate 0 tests CUDA on it. Second try: Standard_NC40ads_H100_v5.
#disable-next-line no-unused-params
param maxMachinesPerOrder int = 1 // parallel per-song analysis uses several; limited by quota
#disable-next-line no-unused-params
param hardTimeLimitMinutes int = 720 // the machine terminates itself at this limit
#disable-next-line no-unused-params
param deleteDiskWithMachine bool = true // OPS-PER-USE 6: no network volume, the disk is deleted with the machine
#disable-next-line no-unused-params
param workerIdentityPrincipalId string = '' // would get Storage Blob Data Reader on the models container only

output deployed bool = false
