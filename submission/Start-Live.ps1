param([string]$SettingsFile = (Join-Path $PSScriptRoot 'settings-live008.json'), [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'

# Attach only. No installation, server launch, model command, process signal,
# authentication read, POST, retry, arbitrary URL or public network request.
function Require([bool]$Value, [string]$Code) {
    if (-not $Value) { throw ('MNC_ATTACH_' + $Code) }
}
function SHA256([byte[]]$Bytes) {
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($algorithm.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $algorithm.Dispose() }
}
function Get-LocalBytes([string]$Path, [int]$Limit) {
    Require ($Path -match '^/(?:product-start|__mnc_design/[0-9]{3}/(?:operator\.(?:css|js)|report\.(?:css|js)|logo\.png))$') 'FIXED_GET_PATH'
    $request = [Net.HttpWebRequest]::Create('http://127.0.0.1:8912' + $Path)
    $request.Method = 'GET'; $request.AllowAutoRedirect = $false; $request.Proxy = $null
    # Read-only HTTP wait, not a model/service lifetime or cancellation timer.
    $request.Timeout = 60000; $request.ReadWriteTimeout = 60000
    $request.Headers['Cache-Control'] = 'no-store'
    $response = $null; $stream = $null; $memory = $null
    try {
        $response = $request.GetResponse()
        Require ([int]$response.StatusCode -eq 200) 'EXISTING_UI_NOT_READY'
        if ($Path -ceq '/product-start') {
            Require ($response.Headers['X-MNC-Presentation'] -ceq 'local-redesign-v1') 'EXISTING_UI_SIGNATURE_MISMATCH'
        }
        Require ([string]::IsNullOrEmpty($response.Headers['Content-Encoding']) -or $response.Headers['Content-Encoding'] -ceq 'identity') 'UNEXPECTED_ENCODING'
        $stream = $response.GetResponseStream(); $memory = New-Object IO.MemoryStream
        $buffer = New-Object byte[] 32768
        while (($read = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
            Require ($memory.Length + $read -le $Limit) 'RESPONSE_BOUNDS'
            $memory.Write($buffer, 0, $read)
        }
        Require ($memory.Length -gt 0) 'EMPTY_RESPONSE'
        return ,$memory.ToArray()
    } finally {
        if ($memory) { $memory.Dispose() }; if ($stream) { $stream.Dispose() }; if ($response) { $response.Dispose() }
    }
}

try {
    Require (Test-Path -LiteralPath $SettingsFile -PathType Leaf) 'SETTINGS_MISSING_USE_FINAL_PUBLIC_PINS'
    $file = Get-Item -LiteralPath $SettingsFile
    Require (($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0 -and $file.Length -gt 0 -and $file.Length -le 65536) 'SETTINGS_FILE'
    $settings = [IO.File]::ReadAllText($file.FullName) | ConvertFrom-Json
    $required = @('schema_version','mode','entry_url','presentation_build','expected_assets')
    Require (@($settings.PSObject.Properties.Name | Where-Object { $_ -notin $required }).Count -eq 0 -and @($settings.PSObject.Properties.Name).Count -eq $required.Count) 'SETTINGS_KEYS'
    Require ($settings.schema_version -eq 1 -and $settings.mode -ceq 'attach_existing_local_ui_only' -and $settings.entry_url -ceq 'http://127.0.0.1:8912/product-start') 'FIXED_EXISTING_HOST'
    Require ($settings.presentation_build -cmatch '^[0-9]{3}$') 'BUILD_PIN_REQUIRED'
    $names = @('operator.css','operator.js','report.css','report.js','logo.png')
    Require (@($settings.expected_assets).Count -eq $names.Count) 'FIVE_PUBLIC_ASSET_PINS_REQUIRED'
    foreach ($name in $names) {
        $rows = @($settings.expected_assets | Where-Object { $_.name -ceq $name })
        Require ($rows.Count -eq 1) 'UNIQUE_ASSET_PIN'
        $asset = $rows[0]
        Require (@($asset.PSObject.Properties.Name | Where-Object { $_ -notin @('name','sha256','bytes') }).Count -eq 0 -and @($asset.PSObject.Properties.Name).Count -eq 3) 'ASSET_KEYS'
        Require ($asset.sha256 -cmatch '^[0-9a-f]{64}$' -and $asset.sha256 -cne ('0' * 64) -and $asset.bytes -ge 1 -and $asset.bytes -le 2097152) 'FINAL_ASSET_PIN_REQUIRED'
    }
    $htmlBytes = Get-LocalBytes '/product-start' 4194304
    $html = [Text.Encoding]::UTF8.GetString($htmlBytes)
    $build = [string]$settings.presentation_build
    Require ($html.Contains('data-mnc-build="' + $build + '"') -and $html.Contains('/__mnc_design/' + $build + '/')) 'PRESENTATION_BUILD_MISMATCH'
    foreach ($asset in $settings.expected_assets) {
        $bytes = Get-LocalBytes ('/__mnc_design/' + $build + '/' + $asset.name) 2097152
        Require ($bytes.Length -eq $asset.bytes -and (SHA256 $bytes) -ceq $asset.sha256) 'PUBLIC_ASSET_BYTES_MISMATCH'
    }
    Write-Host 'Existing UI and its public build assets match. Models and original services remain untouched.'
    Write-Host 'This is an existing-host attachment, not a new installation or a model-readiness certification.'
    if (-not $CheckOnly) { Start-Process 'http://127.0.0.1:8912/product-start' }
    exit 0
} catch {
    $code = if ($_.Exception.Message -cmatch '^MNC_ATTACH_[A-Z0-9_]+$') { $_.Exception.Message } else { 'MNC_ATTACH_EXISTING_HOST_PREREQUISITE_UNAVAILABLE' }
    Write-Host $code
    Write-Host 'The existing configured host/UI must be running with the matching build. No service was started, stopped or retried.'
    exit 1
}
