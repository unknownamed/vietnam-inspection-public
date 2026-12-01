param([ValidateSet('Start','Stop','Setup')][string]$Action = 'Start', [string]$InstallationRegistration = '')
$ErrorActionPreference = 'Stop'
$releaseFolder = $PSScriptRoot
$settingsPath = Join-Path $releaseFolder 'product_release_settings_v9.json'
$sessionPath = Join-Path $releaseFolder 'product_release_session_v9.json'

function Require-Condition($value, [string]$code) { if (-not $value) { throw $code } }
function Read-Json([string]$path) { Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json }
function Get-ReleaseSHA([string]$path) {
    $algorithm=[Security.Cryptography.SHA256]::Create()
    $stream=[IO.File]::OpenRead($path)
    try { -join ($algorithm.ComputeHash($stream) | ForEach-Object { $_.ToString('x2') }) }
    finally { $stream.Dispose();$algorithm.Dispose() }
}
function Read-Pin($pin) {
    Require-Condition ($null -ne $pin -and $pin.bytes -gt 0 -and $pin.bytes -le 8388608) 'release_pin_required'
    $item = Get-Item -LiteralPath $pin.path
    Require-Condition (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'release_no_link'
    Require-Condition ($item.Length -eq $pin.bytes) 'release_size_changed'
    Require-Condition ((Get-ReleaseSHA $item.FullName) -ceq $pin.sha256) 'release_SHA_changed'
    $item.FullName
}
function Atomic-NewJson([string]$path, $value) {
    $raw = [Text.UTF8Encoding]::new($false).GetBytes(($value | ConvertTo-Json -Depth 30))
    $stream = [IO.File]::Open($path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $stream.Write($raw,0,$raw.Length);$stream.Flush($true) } finally { $stream.Dispose() }
}
function Save-LocalSetting($pin) {
    $temporary = Join-Path $releaseFolder ('product_release_setup_' + [Guid]::NewGuid().ToString() + '.json')
    Atomic-NewJson $temporary $pin
    Move-Item -LiteralPath $temporary -Destination $settingsPath -Force
}
function Open-Setup {
    Add-Type -AssemblyName System.Windows.Forms
    $dialog = [Windows.Forms.OpenFileDialog]::new()
    $dialog.Title = '승인된 설치 등록 선택 / Chọn đăng ký cài đặt đã duyệt'
    $dialog.Filter = 'Installation registration (*.json)|*.json'
    if ($dialog.ShowDialog() -ne [Windows.Forms.DialogResult]::OK) { throw 'release_setup_cancelled' }
    Use-InstallationRegistration $dialog.FileName
}
function Use-InstallationRegistration([string]$path) {
    $item = Get-Item -LiteralPath $path
    $pin = @{path=$item.FullName;bytes=$item.Length;sha256=(Get-ReleaseSHA $item.FullName)}
    $null = Validate-Binding $pin
    Save-LocalSetting $pin
}
function Same-ReleasePin($a,$b,[string]$root) {
    if ($null -eq $a -or $null -eq $b) { return $false }
    if (@($a.PSObject.Properties).Count -ne 3 -or @($b.PSObject.Properties).Count -ne 3) { return $false }
    return ($a.sha256 -cmatch '^[a-f0-9]{64}$' -and $a.sha256 -ceq $b.sha256 -and $a.bytes -gt 0 -and $a.bytes -eq $b.bytes -and (Resolve-InstalledPath $a.path $root) -ceq (Resolve-InstalledPath $b.path $root))
}
function Validate-ManualQueryPolicy($binding,$template,[string]$root) {
    if ($binding.query_authority_kind -ceq 'Root_finite_functional_acceptance') {
        Require-Condition ($null -eq $binding.future_user_click_query_policy -and $null -eq $template.manual_query_policy) 'release_finite_kind_no_manual_policy'
        return
    }
    $policyPin=$binding.future_user_click_query_policy
    Require-Condition (Same-ReleasePin $policyPin $template.manual_query_policy $root) 'release_exact_manual_policy_reference'
    $registered=@($template.source_pins | Where-Object { Same-ReleasePin $_ $policyPin $root })
    Require-Condition ($registered.Count -eq 1) 'release_manual_policy_registered_exactly_once'
    $policyPath=Resolve-InstalledPath $policyPin.path $root
    $policy=Read-Json (Read-Pin ([pscustomobject]@{path=$policyPath;sha256=$policyPin.sha256;bytes=$policyPin.bytes}))
    Require-Condition ($policy.schema_version -eq 1 -and $policy.review_state -ceq 'Root_reviewed_product_manual_query_policy_v1' -and $policy.scope -ceq $binding.scope) 'release_reviewed_same_scope_manual_policy'
    $forwards=1
    if ($binding.scope -ceq 'surface-native9') { $forwards=9 }
    Require-Condition ($policy.maximum_backbone_forwards_per_request -eq $forwards) 'release_fixed_original_query_forward_limit'
    Require-Condition ($policy.manual_confirmed_request_only -eq $true -and $policy.automatic_query -eq $false -and $policy.optimizer_updates -eq 0 -and $policy.REF_CAL_forwards -eq 0) 'release_manual_only_no_training_or_CAL'
    Require-Condition ($policy.native_confirmed_ROI_required -eq $true -and $policy.current_original_resource_admission_required -eq $true -and $policy.single_owner_required -eq $true -and $policy.STOP_and_owned_cleanup_required -eq $true) 'release_original_query_protection_required'
    Require-Condition ($policy.model_preprocess_head_policy_engine_unchanged -eq $true) 'release_original_model_and_engine_unchanged'
    $guards=@($policy.reviewed_existing_guard_source_pins)
    Require-Condition ($guards.Count -gt 0) 'release_original_guard_source_evidence_required'
    $seen=@{}
    foreach ($guard in $guards) {
        $guardPath=Resolve-InstalledPath $guard.path $root
        Require-Condition (-not $seen.ContainsKey($guardPath)) 'release_no_duplicate_guard_evidence'
        $seen[$guardPath]=$true
        $matches=@($template.source_pins | Where-Object { Same-ReleasePin $_ $guard $root })
        Require-Condition ($matches.Count -eq 1) 'release_original_guard_pin_not_registered'
        $null=Read-Pin ([pscustomobject]@{path=$guardPath;sha256=$guard.sha256;bytes=$guard.bytes})
    }
    # Validation only: never translate policy fields into engine arguments or mutate the template.
}
function Validate-Binding($pin) {
    $binding = Read-Json (Read-Pin $pin)
    Require-Condition ($binding.review_state -ceq 'Root_reviewed_product_demo_installation_v9') 'release_installation_not_reviewed'
    Require-Condition ($binding.scope -cin @('thread-conditional','casting-api14','surface-native9')) 'release_scope_not_supported'
    Require-Condition ($binding.automatic_query -eq $false -and $binding.automatic_install -eq $false) 'release_no_automatic_operations'
    Require-Condition ($binding.installed_original_precision_environment -eq $true -and $binding.remote_connector_provisioned -eq $true) 'release_external_installation_required'
    $manifestPath = Join-Path $releaseFolder 'product_release_manifest_v9.json'
    Require-Condition ((Get-ReleaseSHA $manifestPath) -ceq $binding.package_manifest_sha256) 'release_package_binding_changed'
    $manifest = Read-Json $manifestPath
    Require-Condition ($manifest.release_id -ceq $binding.release_id -and $manifest.scope -ceq $binding.scope) 'release_same_package_scope'
    foreach ($entry in $manifest.files) {
        $localFile = [IO.Path]::GetFullPath((Join-Path $releaseFolder $entry.path))
        Require-Condition ($localFile.StartsWith($releaseFolder.TrimEnd('\') + '\',[StringComparison]::OrdinalIgnoreCase)) 'release_package_path'
        $null = Read-Pin @{path=$localFile;sha256=$entry.sha256;bytes=$entry.bytes}
    }
    $root = [IO.Path]::GetFullPath($binding.installed_root).TrimEnd('\')
    Require-Condition (Test-Path -LiteralPath $root -PathType Container) 'release_installed_root_missing'
    $python = Read-Pin $binding.python
    $profile = Read-Pin $binding.owned_session_profile
    Require-Condition ($python -ceq (Join-Path $root '.venv\Scripts\python.exe')) 'release_original_Python_required'
    Require-Condition ($profile.StartsWith($root + '\profiles\',[StringComparison]::OrdinalIgnoreCase) -and $profile.EndsWith('.py')) 'release_owned_profile_path'
    Require-Condition ($binding.session_derivation.allowed_fields.Count -eq 1 -and $binding.session_derivation.allowed_fields[0] -ceq 'out_dir') 'release_exact_outdir_derivation_only'
    Require-Condition ($binding.query_authority_kind -cin @('Root_finite_functional_acceptance','Root_reviewed_user_click_policy')) 'release_query_authority_explicit'
    $template = Read-Json (Read-Pin $binding.session_template)
    Require-Condition ($template.review_state -ceq 'Root_reviewed_owned_product_session_v1' -and $template.scope -ceq $binding.scope) 'release_template_scope'
    Require-Condition ($template.automatic_query -eq $false -and $template.automatic_install -eq $false -and $template.parent_SSH -eq $false) 'release_template_no_auto'
    Require-Condition ($template.CPU_processors -eq 2 -and $template.private_Job_MiB -eq 8192) 'release_template_private_Job'
    $profilePin = @($template.source_pins | Where-Object { (Resolve-InstalledPath $_.path $root) -ceq $profile })
    Require-Condition ($profilePin.Count -eq 1 -and $profilePin[0].sha256 -ceq $binding.owned_session_profile.sha256) 'release_registered_owned_profile'
    Require-Condition ($template.functional_budget.sha256 -ceq $binding.query_authority.sha256 -and $template.functional_budget.bytes -eq $binding.query_authority.bytes -and (Resolve-InstalledPath $template.functional_budget.path $root) -ceq (Read-Pin $binding.query_authority)) 'release_original_query_authority_unchanged'
    Validate-ManualQueryPolicy $binding $template $root

    @{binding=$binding;root=$root;python=$python;profile=$profile;template=$template}
}
function Resolve-InstalledPath([string]$path,[string]$root) {
    if (-not [IO.Path]::IsPathRooted($path)) { $path=Join-Path $root $path }
    [IO.Path]::GetFullPath($path)
}
function Validate-Derived($record,$install) {
    Require-Condition ($record.template_sha256 -ceq $install.binding.session_template.sha256) 'release_same_template'
    $registrationPath=Resolve-InstalledPath $record.registration.path $install.root
    Require-Condition ([IO.Path]::GetDirectoryName($registrationPath) -ceq (Join-Path $install.root 'runtime\product-release-registrations-v2') -and [IO.Path]::GetFileNameWithoutExtension($registrationPath) -ceq $record.launch_id) 'release_exact_derived_registration_namespace'
    $registration = Read-Json (Read-Pin $record.registration)
    $output = Resolve-InstalledPath $registration.out_dir $install.root
    Require-Condition ($output -ceq $record.out_dir -and [IO.Path]::GetDirectoryName($output) -ceq (Join-Path $install.root 'runtime\product-owned-sessions-v1')) 'release_exact_output_namespace'
    $identifier = [IO.Path]::GetFileName($output)
    $parsedUUID=[Guid]::Empty
    Require-Condition ([Guid]::TryParseExact($identifier,'D',[ref]$parsedUUID) -and $identifier -ceq $record.launch_id) 'release_derived_output_UUID'
    $expected=$install.template | ConvertTo-Json -Depth 100 | ConvertFrom-Json
    $expected.out_dir=$output
    Require-Condition (@($expected.PSObject.Properties).Count -eq @($registration.PSObject.Properties).Count) 'release_no_added_registration_fields'
    foreach ($property in $expected.PSObject.Properties) {
        $a=ConvertTo-Json -InputObject $property.Value -Depth 100 -Compress
        $b=ConvertTo-Json -InputObject ($registration.($property.Name)) -Depth 100 -Compress
        Require-Condition ($a -ceq $b) 'release_only_outdir_may_change'
    }
    $registration
}
function Quote-Argument([string]$value) {
    Require-Condition ($value -notmatch '["\r\n]') 'release_argument_invalid'
    '"' + $value + '"'
}
function Parent-IsSame($record) {
    $process = Get-Process -Id $record.parent_pid -ErrorAction SilentlyContinue
    $null -ne $process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -ceq $record.parent_created_ticks
}
try {
    Require-Condition ([string]::IsNullOrEmpty($InstallationRegistration) -or $Action -eq 'Setup') 'release_registration_argument_setup_only'
    if ($Action -eq 'Setup' -and -not [string]::IsNullOrEmpty($InstallationRegistration)) {
        Use-InstallationRegistration $InstallationRegistration
    } elseif ($Action -eq 'Setup' -or -not (Test-Path -LiteralPath $settingsPath)) { Open-Setup }
    if ($Action -eq 'Setup') { Write-Host '설정 저장 / Đã lưu cài đặt';exit 0 }
    $configurationPin = Read-Json $settingsPath
    $install = Validate-Binding $configurationPin
    $binding = $install.binding
    if ($Action -eq 'Stop') {
        Require-Condition (Test-Path -LiteralPath $sessionPath) 'release_no_started_session'
        $record = Read-Json $sessionPath
        Require-Condition ($record.installation_sha256 -ceq $configurationPin.sha256) 'release_stop_same_installation'
        $registration = Validate-Derived $record $install
        if (Parent-IsSame $record) {
            $stop = Join-Path $record.out_dir 'STOP'
            if (-not (Test-Path -LiteralPath $stop)) { Atomic-NewJson $stop @{purpose='operator_requested_stop_exact_release_session';registration=$record.registration} }
            Write-Host '종료 요청 · 원격 정리와 종료 확인을 기다리세요. / Đã yêu cầu dừng · Chờ xác minh thu dọn.'
        } else {
            Require-Condition (Test-Path -LiteralPath (Join-Path $record.out_dir 'completion.json')) 'release_unknown_termination_requires_administrator'
            Write-Host '종료 기록을 확인하세요. / Kiểm tra biên bản kết thúc.'
        }
        exit 0
    }
    if (Test-Path -LiteralPath $sessionPath) {
        $previous = Read-Json $sessionPath
        Require-Condition (-not (Parent-IsSame $previous)) 'release_session_running_use_stop'
        $completion = Read-Json (Join-Path $previous.out_dir 'completion.json')
        Require-Condition ($completion.cleanup.cleanup_verified -eq $true -and $completion.cleanup.remaining_processes -eq 0 -and $completion.port_closed -eq $true -and $completion.source_post_verified -eq $true) 'release_previous_cleanup_not_closed'
    }
    $launchId=[Guid]::NewGuid().ToString('D')
    $registration=$install.template | ConvertTo-Json -Depth 100 | ConvertFrom-Json
    $registration.out_dir=Join-Path $install.root ('runtime\product-owned-sessions-v1\'+$launchId)
    $registrationDirectory=Join-Path $install.root 'runtime\product-release-registrations-v2'
    $null=[IO.Directory]::CreateDirectory($registrationDirectory)
    $registrationPath=Join-Path $registrationDirectory ($launchId+'.json')
    Atomic-NewJson $registrationPath $registration
    $ticket=@{path=$registrationPath;bytes=(Get-Item -LiteralPath $registrationPath).Length;sha256=(Get-ReleaseSHA $registrationPath)}
    $selected=@{ticket=$ticket;registration=$registration}
    $arguments = @('-B',$install.profile,'--session-registration',$selected.ticket.path,'--sha256',$selected.ticket.sha256,'--launch')
    $encodedArguments = ($arguments | ForEach-Object { Quote-Argument $_ }) -join ' '
    $parent = Start-Process -FilePath $install.python -ArgumentList $encodedArguments -WorkingDirectory $install.root -WindowStyle Hidden -PassThru
    $record = @{launch_id=$launchId;template_sha256=$binding.session_template.sha256;installation_sha256=$configurationPin.sha256;registration=$selected.ticket;out_dir=$selected.registration.out_dir;parent_pid=$parent.Id;parent_created_ticks=$parent.StartTime.ToUniversalTime().Ticks.ToString()}
    if (Test-Path -LiteralPath $sessionPath) {
        Move-Item -LiteralPath $sessionPath -Destination (Join-Path $releaseFolder ('product_release_previous_' + [Guid]::NewGuid().ToString() + '.json'))
    }
    $null=Validate-Derived $record $install
    Atomic-NewJson $sessionPath $record
    $readyPath = Join-Path $record.out_dir 'server-ready.json'
    for ($attempt=0;$attempt -lt 120;$attempt++) {
        if (Test-Path -LiteralPath $readyPath) {
            $ready = Read-Json $readyPath
            Require-Condition ($ready.state -ceq 'owned_loopback_ready_no_query_initiated' -and $ready.scope -ceq $binding.scope -and $ready.port -eq $selected.registration.port -and $ready.data_dir -ceq (Resolve-InstalledPath $selected.registration.data_dir $install.root)) 'release_ready_same_store_scope_port'
            Start-Process ('http://127.0.0.1:' + $ready.port + '/')
            Write-Host '검사 화면 열기 / Đang mở màn hình kiểm tra';exit 0
        }
        Require-Condition (Parent-IsSame $record) 'release_parent_exited_check_owned_record'
        Start-Sleep -Milliseconds 500
    }
    throw 'release_start_pending_use_stop_no_force_kill'
} catch {
    # Display only a controlled code; no raw paths, credentials or arbitrary exceptions.
    $code = if ($_.Exception.Message -match '^release_[a-zA-Z_]+$') { $_.Exception.Message } else { 'release_setup_or_start_failed' }
    Write-Host ('실행 확인 필요 / Cần kiểm tra: ' + $code)
    Read-Host 'Enter';exit 1
}
