param([string]$SettingsFile = (Join-Path $PSScriptRoot 'settings.json'), [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'

# Standalone packaged DEMO only: file reads and an optional browser file open.
# No HTTP, server/port, backend/model lifecycle, private registration or retries.
function Require([bool]$Value,[string]$Code) { if (-not $Value) { throw ('MNC_DEMO_' + $Code) } }
function SHA256([byte[]]$Bytes) {
    $hash = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($hash.ComputeHash($Bytes))).Replace('-','').ToLowerInvariant() }
    finally { $hash.Dispose() }
}
function Package-File([string]$Relative) {
    Require ($Relative -cmatch '^demo/[A-Za-z0-9.-]+$') 'FIXED_PACKAGE_PATH'
    $root = [IO.Path]::GetFullPath($PSScriptRoot)
    $full = [IO.Path]::GetFullPath((Join-Path $root $Relative))
    Require ($full.StartsWith($root + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) 'PACKAGE_BOUNDARY'
    $item = Get-Item -LiteralPath $full
    Require (-not $item.PSIsContainer -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'PLAIN_PACKAGE_FILE'
    $directory = $item.Directory
    while ($directory -and $directory.FullName -cne $root) {
        Require (($directory.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'PLAIN_PACKAGE_DIRECTORY'
        $directory = $directory.Parent
    }
    return $full
}
try {
    $settingsItem = Get-Item -LiteralPath $SettingsFile
    Require (-not $settingsItem.PSIsContainer -and $settingsItem.Length -gt 0 -and $settingsItem.Length -le 65536 -and ($settingsItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'SETTINGS_FILE'
    $settings = [IO.File]::ReadAllText($settingsItem.FullName) | ConvertFrom-Json
    $keys = @('schema_version','mode','entry_file','presentation_build','expected_files')
    Require (@($settings.PSObject.Properties.Name).Count -eq $keys.Count -and @($settings.PSObject.Properties.Name | Where-Object { $_ -notin $keys }).Count -eq 0) 'SETTINGS_KEYS'
    Require ($settings.schema_version -eq 1 -and $settings.mode -ceq 'standalone_demo_file_only' -and $settings.entry_file -ceq 'demo/demo.html' -and $settings.presentation_build -ceq '009') 'DEMO_ENTRY_CONFIGURATION'
    $names = @('demo-pdf-v2.js','demo-sample.js','demo.css','demo.html','demo.js','logo.png','operator.css','operator.js','report.css','report.js','roi-fine-controls.css','roi-fine-controls.js','roi-pointer-v2.css','roi-pointer-v2.js')
    Require (@($settings.expected_files).Count -eq $names.Count) 'FOURTEEN_PACKAGE_PINS'
    foreach ($name in $names) {
        $rows = @($settings.expected_files | Where-Object { $_.path -ceq ('demo/' + $name) })
        Require ($rows.Count -eq 1) 'UNIQUE_PACKAGE_PIN'
        $row = $rows[0]
        Require (@($row.PSObject.Properties.Name).Count -eq 3 -and @($row.PSObject.Properties.Name | Where-Object { $_ -notin @('path','sha256','bytes') }).Count -eq 0) 'PIN_KEYS'
        Require ($row.sha256 -cmatch '^[0-9a-f]{64}$' -and $row.bytes -ge 1 -and $row.bytes -le 4194304) 'PIN_VALUES'
        $file = Package-File $row.path
        $raw = [IO.File]::ReadAllBytes($file)
        Require ($raw.Length -eq $row.bytes -and (SHA256 $raw) -ceq $row.sha256) 'PACKAGE_SHA_MISMATCH'
    }
    $entry = Package-File $settings.entry_file
    $html = [IO.File]::ReadAllText($entry)
    $references = [regex]::Matches($html,'(?:src|href)="\./([^"?#]+)"')
    foreach ($reference in $references) {
        $relative = 'demo/' + $reference.Groups[1].Value
        Require (@($settings.expected_files | Where-Object { $_.path -ceq $relative }).Count -eq 1) 'RELATIVE_DEPENDENCY_NOT_PINNED'
        $null = Package-File $relative
    }
    $resources = [regex]::Matches($html,'<(?:script|link)\b[^>]*(?:src|href)="([^"]+)"')
    foreach ($resource in $resources) { Require ($resource.Groups[1].Value.StartsWith('./')) 'LOCAL_RESOURCES_ONLY' }
    Write-Host 'Packaged DEMO009: fourteen file hashes and relative dependencies match. No HTTP or model request was made.'
    Write-Host 'This is a file check only, not a browser, inspection, PDF-render or viewer PASS.'
    if (-not $CheckOnly) { Start-Process -FilePath ([Uri]$entry).AbsoluteUri }
    exit 0
} catch {
    $code = if ($_.Exception.Message -cmatch '^MNC_DEMO_[A-Z0-9_]+$') { $_.Exception.Message } else { 'MNC_DEMO_PACKAGE_OR_BROWSER_PREREQUISITE_UNAVAILABLE' }
    Write-Host $code
    Write-Host 'No server, port, backend or model was started, stopped, loaded or retried.'
    exit 1
}
