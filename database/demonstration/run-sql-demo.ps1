$ErrorActionPreference = 'Stop'
$databaseName = 'msme_document_intelligence'
$sqlFolder = (Resolve-Path (Join-Path $PSScriptRoot '..\postgresql')).Path
$queryFiles = @(
    '04_basic_queries.sql',
    '05_join_queries.sql',
    '06_aggregate_queries.sql',
    '07_subqueries.sql',
    '08_views.sql',
    '09_transactions.sql',
    '10_functions.sql',
    '11_verification_queries.sql'
)

foreach ($fileName in $queryFiles) {
    $filePath = Join-Path $sqlFolder $fileName
    Write-Host "Running $fileName"
    & psql -U postgres -d $databaseName -v ON_ERROR_STOP=1 -f $filePath
    if ($LASTEXITCODE -ne 0) {
        throw "Query demonstration stopped at $fileName with psql exit code $LASTEXITCODE."
    }
}
