param([ValidateSet('Setup','Start','Stop')][string]$Action='Start', [ValidateSet('thread','surface','team-named','team-warm','')][string]$Product='', [string]$InstallationRegistration='')
$ErrorActionPreference='Stop'
$releaseFolder=$PSScriptRoot
$settingsPath=Join-Path $releaseFolder 'product_release_settings_v15.json'
$ports=@{'thread'=8891;'surface'=8901;'team-named'=8902;'team-warm'=8897}
$modes=@{'thread'='explicit_confirmed_Thread_conditional';'surface'='resident_Surface_native9_named_ROI';'team-named'='typed_Team_named_ROI_current_original_reuse';'team-warm'='explicit_confirmed_Team_warm_whole_capture'}
function Require($v,[string]$code) {if (-not $v) {throw $code}}
function Read-Json([string]$p) {Get-Content -LiteralPath $p -Raw -Encoding UTF8 | ConvertFrom-Json}
function SHA([string]$p) {
    $h=[Security.Cryptography.SHA256]::Create();$s=[IO.File]::OpenRead($p)
    try {-join ($h.ComputeHash($s) | ForEach-Object {$_.ToString('x2')})} finally {$s.Dispose();$h.Dispose()}
}
function Read-Pin($pin) {
    Require ($null -ne $pin -and $pin.bytes -gt 0 -and $pin.bytes -le 8388608 -and $pin.sha256 -cmatch '^[0-9a-f]{64}$') 'release15_pin_required'
    Require ([IO.Path]::IsPathRooted($pin.path)) 'release15_absolute_private_pin'
    $f=Get-Item -LiteralPath $pin.path
    $cursor=$f
    while ($null -ne $cursor) {Require (($cursor.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'release15_no_alias';$cursor=if ($cursor.PSIsContainer) {$cursor.Parent} else {$cursor.Directory}}
    Require (-not $f.PSIsContainer -and ($f.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0 -and $f.Length -eq $pin.bytes -and (SHA $f.FullName) -ceq $pin.sha256) 'release15_pin_changed'
    $f.FullName
}
function Same-Pin($a,$b) {
    $null -ne $a -and $null -ne $b -and $a.path -ceq $b.path -and $a.sha256 -ceq $b.sha256 -and $a.bytes -eq $b.bytes
}
function New-Json([string]$path,$value) {
    $b=[Text.UTF8Encoding]::new($false).GetBytes(($value | ConvertTo-Json -Depth 100))
    $s=[IO.File]::Open($path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {$s.Write($b,0,$b.Length);$s.Flush($true)} finally {$s.Dispose()}
}
function Validate-Package($binding) {
    $manifestPath=Join-Path $releaseFolder 'product_release_manifest_v15.json'
    Require ((SHA $manifestPath) -ceq $binding.package_manifest_sha256) 'release15_package_changed'
    $m=Read-Json $manifestPath
    Require ($m.release_id -ceq $binding.release_id -and $m.entry_mode -ceq 'attach_only_keep_existing_owner' -and $m.portable_new_PC_qualified -eq $false) 'release15_package_scope'
    Require ($m.files.Count -ge 6 -and $m.files.Count -le 200) 'release15_package_members'
    $seen=@{}
    foreach ($row in $m.files) {
        Require ($row.path -cmatch '^[A-Za-z0-9_./-]+$' -and $row.path -notmatch '(^|/)\.\.?(/|$)' -and -not $seen.ContainsKey($row.path)) 'release15_package_path'
        $seen[$row.path]=$true
        $path=[IO.Path]::GetFullPath((Join-Path $releaseFolder $row.path))
        Require ($path.StartsWith($releaseFolder.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) 'release15_package_escape'
        $null=Read-Pin @{path=$path;sha256=$row.sha256;bytes=$row.bytes}
    }
}
function Validate-Installation($pin) {
    $b=Read-Json (Read-Pin $pin)
    Require ($b.review_state -ceq 'Root_reviewed_retained_named_ROI_release_installation_v15' -and $b.entry_mode -ceq 'attach_only_keep_existing_owner') 'release15_Root_installation_required'
    foreach ($flag in @('automatic_query','automatic_preload','automatic_install','automatic_restart','automatic_tunnel','borrowed_service_signals_allowed')) {Require ($b.$flag -eq $false) 'release15_no_automatic_or_owner_operations'}
    Require (@($b.products.PSObject.Properties.Name).Count -eq 4) 'release15_four_fixed_entries'
    foreach ($key in $ports.Keys) {Require ($null -ne $b.products.$key) 'release15_four_fixed_entries'}
    Validate-Package $b
    $b
}
function Validate-Service($b,[string]$key) {
    $s=$b.products.$key
    Require ($s.mode -ceq $modes[$key] -and $s.port -eq $ports[$key] -and $s.host -ceq '127.0.0.1' -and $s.path -ceq '/' -and $s.borrowed_owner -eq $true) 'release15_fixed_retained_product'
    Require ($s.maximum_model_queries_per_confirmed_request -eq 1 -and $s.maximum_encoder_forwards_per_request -eq $(if ($key -ceq 'surface') {9} else {1}) -and $s.automatic_query -eq $false -and $s.independent_region_inference -eq $false) 'release15_product_policy'
    $id=[Guid]::Empty
    Require ([Guid]::TryParseExact($s.owner_session_id,'D',[ref]$id) -and $id.ToString('D') -ceq $s.owner_session_id) 'release15_owner_UUID'
    Require ([Guid]::TryParseExact($s.store_id,'D',[ref]$id) -and $id.ToString('D') -ceq $s.store_id) 'release15_store_UUID'
    foreach ($keyPin in @('registration','start','ready','owner_observation','functional_qualification','manual_query_authority')) {$null=Read-Pin $s.$keyPin}
    $proof=Read-Json (Read-Pin $s.attach_qualification)
    Require ($proof.review_state -ceq 'Root_reviewed_current_retained_product_attach_v15' -and $proof.product -ceq $key -and $proof.mode -ceq $s.mode -and $proof.port -eq $s.port -and $proof.owner_session_id -ceq $s.owner_session_id -and $proof.store_id -ceq $s.store_id) 'release15_actual_attach_qualification_required'
    Require ($proof.actual_functional_acceptance -eq $true -and $proof.original_owner_private_Job_evidence_verified -eq $true -and $proof.private_Job_assigned_before_resume -eq $true -and $proof.private_Job_breakaway_allowed -eq $false -and $proof.original_precision_and_policy_unchanged -eq $true -and $proof.borrowed_service_signals_allowed -eq $false -and $proof.automatic_query -eq $false) 'release15_actual_not_source_only'
    Require ($proof.named_ROI_qualified -eq ($key -in @('surface','team-named'))) 'release15_truthful_named_ROI_scope'
    foreach ($keyPin in @('registration','start','ready','owner_observation','functional_qualification','manual_query_authority')) {Require (Same-Pin $proof.$keyPin $s.$keyPin) 'release15_same_actual_evidence'}
    if ($key -ceq 'team-named') {Require ($proof.qualified_operator_path -ceq 'explicit_button_verified_current_original_reuse_and_saved_R1' -and $proof.automatic_R1_reopen_qualified -eq $true -and $proof.fresh_named_ROI_button_model_query_qualified -eq $false) 'release15_Team_actual_reuse_scope_only'}
    Require ($proof.entry_source_pins.Count -ge 1 -and $proof.entry_source_pins.Count -le 250) 'release15_exact_source_graph'
    foreach ($r in $proof.entry_source_pins) {$null=Read-Pin $r}
    Require ([IO.Path]::IsPathRooted($proof.owner_out_dir)) 'release15_absolute_owner_output'
    $out=[IO.Path]::GetFullPath($proof.owner_out_dir)
    if ($key -ceq 'thread') {
        # Original Thread parent intentionally creates runtime sid independently of registration out_dir UUID.
        Require ([Guid]::TryParseExact($s.out_dir_identity,'D',[ref]$id) -and $id.ToString('D') -ceq $s.out_dir_identity -and $s.runtime_session_identity -ceq $s.owner_session_id -and $proof.out_dir_identity -ceq $s.out_dir_identity -and $proof.runtime_session_identity -ceq $s.runtime_session_identity -and $s.ready_filename -ceq 'server-ready.json' -and $proof.ready_filename -ceq 'server-ready.json') 'release15_Thread_two_exact_identities'
        Require ((Test-Path -LiteralPath $out -PathType Container) -and (Get-Item -LiteralPath $out).Name -ceq $s.out_dir_identity) 'release15_Thread_registered_output'
        Require ([IO.Path]::GetFullPath($s.start.path) -ceq (Join-Path $out 'start.json') -and [IO.Path]::GetFullPath($s.ready.path) -ceq (Join-Path $out 'server-ready.json')) 'release15_Thread_fixed_receipt_paths'
        $tr=Read-Json (Read-Pin $s.registration);$ts=Read-Json (Read-Pin $s.start);$td=Read-Json (Read-Pin $s.ready)
        Require ($tr.review_state -ceq 'Root_reviewed_owned_product_session_v1' -and $tr.scope -ceq 'thread-conditional' -and $tr.port -eq 8891 -and [IO.Path]::GetFullPath($tr.out_dir) -ceq $out -and [IO.Path]::GetFileName([IO.Path]::GetFullPath($tr.data_dir)) -ceq $s.store_id) 'release15_Thread_exact_registered_store_output'
        Require ((Same-Pin $ts.session_registration $s.registration) -and $ts.session_id -ceq $s.runtime_session_identity -and $td.session_id -ceq $s.runtime_session_identity -and $ts.scope -ceq 'thread-conditional' -and $td.scope -ceq 'thread-conditional' -and $td.port -eq 8891 -and [IO.Path]::GetFullPath($td.data_dir) -ceq [IO.Path]::GetFullPath($tr.data_dir)) 'release15_Thread_original_session_join'
        Require ($ts.private_Job.job_assigned_before_resume -eq $true -and $ts.private_Job.breakaway_allowed -eq $false -and $ts.private_Job.CPU_logical_processors -eq 2 -and $ts.private_Job.CPU_affinity_mask -eq 3 -and $ts.launcher_identity.is_in_our_private_Job -eq $true -and $td.listener_identity.is_in_our_private_Job -eq $true) 'release15_Thread_original_private_Job'
        Require ($ts.private_Job.pid -eq $ts.launcher_identity.pid -and $ts.private_Job.pid -eq $td.listener_identity.launcher_pid -and $ts.private_Job.process_created_filetime -eq $ts.launcher_identity.process_created_filetime -and $ts.private_Job.process_created_filetime -eq $td.listener_identity.launcher_created_filetime -and $ts.private_Job.owner_sid -ceq $td.listener_identity.owner_sid -and $td.listener_identity.CPU_affinity_mask -eq 3 -and $td.listener_identity.pid -eq $proof.listener_pid) 'release15_Thread_original_launcher_listener_join'
        $recordedLauncher=@($proof.processes | Where-Object {$_.pid -eq $ts.private_Job.pid});$recordedListener=@($proof.processes | Where-Object {$_.pid -eq $td.listener_identity.pid})
        Require ($recordedLauncher.Count -eq 1 -and $recordedListener.Count -eq 1 -and $recordedLauncher[0].process_created_filetime -eq $ts.private_Job.process_created_filetime -and $recordedLauncher[0].owner_sid -ceq $ts.private_Job.owner_sid -and $recordedListener[0].process_created_filetime -eq $td.listener_identity.process_created_filetime -and $recordedListener[0].owner_sid -ceq $td.listener_identity.owner_sid) 'release15_Thread_actual_projection_original_Job_join'
    } else {
        Require ((Test-Path -LiteralPath $out -PathType Container) -and (Get-Item -LiteralPath $out).Name -ceq $s.owner_session_id) 'release15_exact_owner_output'
        Require ([IO.Path]::GetFullPath($s.start.path) -ceq (Join-Path $out 'start.json') -and [IO.Path]::GetFullPath($s.ready.path) -ceq (Join-Path $out 'ready.json')) 'release15_owner_receipt_paths'
    }
    foreach ($name in @('STOP','END_UI_SESSION','completion.json')) {Require (-not (Test-Path -LiteralPath (Join-Path $out $name))) 'release15_owner_closing_or_closed'}
    Require ($proof.processes.Count -ge 2 -and $proof.processes.Count -le 3) 'release15_owner_chain_required'
    $prev=$null;$seen=@{}
    foreach ($row in $proof.processes) {
        Require ($row.pid -gt 0 -and -not $seen.ContainsKey([string]$row.pid) -and $row.affinity_mask -gt 0 -and $row.process_created_filetime -gt 0) 'release15_owner_identity_required'
        $seen[[string]$row.pid]=$true
        $exe=Read-Pin $row.executable_pin
        Require ($exe -ceq $row.executable) 'release15_exact_executable_pin'
        $p=Get-Process -Id $row.pid -ErrorAction Stop
        $c=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$row.pid)
        $sid=Invoke-CimMethod -InputObject $c -MethodName GetOwnerSid
        Require ($p.StartTime.ToUniversalTime().ToFileTimeUtc() -eq $row.process_created_filetime -and $p.Path -ceq $row.executable -and $p.ProcessorAffinity.ToInt64() -eq $row.affinity_mask -and $sid.ReturnValue -eq 0 -and $sid.Sid -ceq $row.owner_sid -and $c.ParentProcessId -eq $row.parent_pid) 'release15_owner_not_current'
        if ($null -ne $prev) {Require ($row.affinity_mask -eq 3 -and $row.parent_pid -eq $prev.pid -and $row.owner_sid -ceq $prev.owner_sid) 'release15_exact_owner_parent_chain'}
        $prev=$row
    }
    Require ($prev.pid -eq $proof.listener_pid) 'release15_listener_chain'
    $listeners=@(Get-NetTCPConnection -State Listen -LocalPort $s.port -ErrorAction SilentlyContinue)
    Require ($listeners.Count -eq 1 -and $listeners[0].LocalAddress -ceq '127.0.0.1' -and $listeners[0].OwningProcess -eq $proof.listener_pid) 'release15_exact_loopback_listener'
    'http://127.0.0.1:'+ $s.port +'/'
}
try {
    Require ([string]::IsNullOrEmpty($InstallationRegistration) -or $Action -ceq 'Setup') 'release15_Setup_argument_only'
    if ($Action -ceq 'Stop') {Write-Host '이 진입점을 종료합니다. 관리자 소유 서비스와 모델은 유지합니다. / Dừng kết nối; giữ dịch vụ và mô hình của chủ sở hữu.';exit 0}
    if ($Action -ceq 'Setup') {
        if (-not $InstallationRegistration) {
            Add-Type -AssemblyName System.Windows.Forms
            $d=[Windows.Forms.OpenFileDialog]::new();$d.Title='관리자 검토 설치 등록 / Đăng ký đã duyệt';$d.Filter='Registration (*.json)|*.json'
            Require ($d.ShowDialog() -eq [Windows.Forms.DialogResult]::OK) 'release15_Setup_cancelled';$InstallationRegistration=$d.FileName
        }
        $f=Get-Item -LiteralPath $InstallationRegistration;$pin=@{path=$f.FullName;sha256=(SHA $f.FullName);bytes=$f.Length}
        $b=Validate-Installation $pin
        foreach ($key in $ports.Keys) {$null=Validate-Service $b $key}
        if (Test-Path -LiteralPath $settingsPath) {Move-Item -LiteralPath $settingsPath -Destination (Join-Path $releaseFolder ('previous-settings-'+[Guid]::NewGuid().ToString('D')+'.json'))}
        New-Json $settingsPath $pin;Write-Host '설정 저장 / Đã lưu cài đặt';exit 0
    }
    Require (Test-Path -LiteralPath $settingsPath) 'release15_run_Setup_first'
    $b=Validate-Installation (Read-Json $settingsPath)
    if (-not $Product) {
        $choice=Read-Host '1 Thread / 2 Surface named ROI / 3 Team named ROI (verified original) / 4 Team fresh whole capture'
        $Product=switch ($choice) {'1' {'thread'} '2' {'surface'} '3' {'team-named'} '4' {'team-warm'} default {throw 'release15_choose_supported_product'}}
    }
    $url=Validate-Service $b $Product
    # Opens the already-owned UI only. No API request, model load, process launch or STOP.
    Start-Process $url
} catch {
    $code=if ($_.Exception.Message -cmatch '^release15_[A-Za-z_]+$') {$_.Exception.Message} else {'release15_owner_or_installation_not_qualified'}
    Write-Host ('확인 필요 / Cần kiểm tra: '+$code);exit 1
}
