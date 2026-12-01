param([ValidateSet('Setup','Start','Stop')][string]$Action='Start', [ValidateSet('thread','surface','team','')][string]$Product='', [string]$InstallationRegistration='')
$ErrorActionPreference='Stop'
$releaseFolder=$PSScriptRoot
$settingsPath=Join-Path $releaseFolder 'product_release_settings_v12.json'
$teamRecordPath=Join-Path $releaseFolder 'product_release_team_session_v12.json'
function Require($value,[string]$code) { if (-not $value) { throw $code } }
function Read-Json([string]$path) { Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json }
function SHA([string]$path) {
    $algorithm=[Security.Cryptography.SHA256]::Create();$stream=[IO.File]::OpenRead($path)
    try { -join ($algorithm.ComputeHash($stream) | ForEach-Object {$_.ToString('x2')}) } finally {$stream.Dispose();$algorithm.Dispose()}
}
function Read-Pin($pin) {
    Require ($null -ne $pin -and $pin.bytes -gt 0 -and $pin.bytes -le 8388608) 'release12_pin_required'
    $file=Get-Item -LiteralPath $pin.path
    Require (($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0 -and $file.Length -eq $pin.bytes -and (SHA $file.FullName) -ceq $pin.sha256) 'release12_pin_changed'
    $file.FullName
}
function New-Json([string]$path,$value) {
    $bytes=[Text.UTF8Encoding]::new($false).GetBytes(($value | ConvertTo-Json -Depth 100))
    $stream=[IO.File]::Open($path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)} finally {$stream.Dispose()}
}
function Quote([string]$value) { Require ($value -notmatch '["\r\n]') 'release12_argument';'"'+$value+'"' }
function Same-Parent($row) {
    $process=Get-Process -Id $row.parent_pid -ErrorAction SilentlyContinue
    $null -ne $process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -ceq $row.parent_created_ticks
}
function Validate-Team($binding) {
    Require ($binding.original_precision_environment -eq $true -and $binding.automatic_query -eq $false -and $binding.automatic_install -eq $false) 'release12_Team_external_environment'
    $root=[IO.Path]::GetFullPath($binding.installed_root).TrimEnd('\')
    Require (Test-Path -LiteralPath $root -PathType Container) 'release12_Team_installation_missing'
    $python=Read-Pin $binding.python;$parent=Read-Pin $binding.owned_parent;$registration=Read-Pin $binding.service_registration
    Require ($python -ceq (Join-Path $root '.venv\Scripts\python.exe') -and $parent -ceq (Join-Path $root 'profiles\reviewed-team-AMF-ANMF-session-v2\run-owned-team-session-v2.py')) 'release12_fixed_Team_entry'
    $id=[Guid]::Empty
    Require ([Guid]::TryParseExact($binding.store_id,'D',[ref]$id) -and $id.ToString('D') -ceq $binding.store_id) 'release12_fixed_Team_store_UUID'
    $reg=Read-Json $registration
    Require ($reg.review_state -ceq 'Root_reviewed_team_AMF_ANMF_manual_service_v2' -and $reg.purpose -ceq 'manual_team_AMF_ANMF_registered_capture_service_v2') 'release12_Team_registration_review'
    Require ($reg.original_three_products_unchanged -eq $true -and $reg.new_training_CAL_GT -eq $false -and $reg.maximum_backbone_forwards_per_request -eq 1 -and $reg.no_automatic_retry -eq $true) 'release12_Team_original_policy'
    $policy=$reg.manual_service_policy
    Require ($policy.trigger -ceq 'explicit_confirmed_operator_query_only' -and $policy.maximum_concurrent_queries -eq 1 -and $policy.maximum_backbone_forwards_per_request -eq 1 -and $policy.automatic_queries -eq $false -and $policy.automatic_retry -eq $false) 'release12_Team_manual_only'
    foreach ($source in $reg.source_pins) {$null=Read-Pin $source}
    @{root=$root;python=$python;parent=$parent;registration=$registration;binding=$binding}
}
function Validate-Installation($pin) {
    $value=Read-Json (Read-Pin $pin)
    Require ($value.review_state -ceq 'Root_reviewed_unified_product_release_installation_v12') 'release12_installation_review'
    Require ($value.automatic_query -eq $false -and $value.automatic_install -eq $false -and $value.automatic_tunnel -eq $false) 'release12_no_automatic_operations'
    $manifestPath=Join-Path $releaseFolder 'product_release_manifest_v12.json'
    Require ((SHA $manifestPath) -ceq $value.package_manifest_sha256) 'release12_package_changed'
    $manifest=Read-Json $manifestPath
    Require ($manifest.release_id -ceq $value.release_id) 'release12_same_release'
    foreach ($row in $manifest.files) {
        $path=[IO.Path]::GetFullPath((Join-Path $releaseFolder $row.path))
        Require ($path.StartsWith($releaseFolder.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) 'release12_package_path'
        $null=Read-Pin @{path=$path;sha256=$row.sha256;bytes=$row.bytes}
    }
    foreach ($product in @('thread','surface')) {
        $install=Read-Json (Read-Pin $value.products.$product.installation)
        $expected=if ($product -ceq 'thread') {'thread-conditional'} else {'surface-native9'}
        Require ($install.review_state -ceq 'Root_reviewed_product_demo_installation_v9' -and $install.scope -ceq $expected) 'release12_component_scope'
        $component=Join-Path $releaseFolder ('products\'+$product+'\product_release_manifest_v9.json')
        Require ((SHA $component) -ceq $install.package_manifest_sha256) 'release12_component_installation_binding'
    }
    $null=Validate-Team $value.products.team
    $value
}
function Setup([string]$path) {
    if ([string]::IsNullOrEmpty($path)) {
        Add-Type -AssemblyName System.Windows.Forms
        $dialog=[Windows.Forms.OpenFileDialog]::new();$dialog.Title='통합 설치 등록 / Đăng ký cài đặt';$dialog.Filter='Installation (*.json)|*.json'
        Require ($dialog.ShowDialog() -eq [Windows.Forms.DialogResult]::OK) 'release12_setup_cancelled';$path=$dialog.FileName
    }
    $file=Get-Item -LiteralPath $path;$pin=@{path=$file.FullName;sha256=(SHA $file.FullName);bytes=$file.Length}
    $value=Validate-Installation $pin
    foreach ($product in @('thread','surface')) { Invoke-Component $product 'Setup' $value.products.$product.installation.path }
    $temporary=Join-Path $releaseFolder ('setup-'+[Guid]::NewGuid().ToString('D')+'.json')
    New-Json $temporary $pin;Move-Item -LiteralPath $temporary -Destination $settingsPath -Force
}
function Invoke-Component([string]$product,[string]$mode,[string]$installation='') {
    $script=Join-Path $releaseFolder ('products\'+$product+'\product_release_launcher_v9.ps1')
    $componentArguments=@('-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',$script,'-Action',$mode)
    if ($mode -ceq 'Setup') {$componentArguments+=@('-InstallationRegistration',$installation)}
    $child=Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList (($componentArguments | ForEach-Object {Quote $_}) -join ' ') -PassThru -WindowStyle Hidden
    $child.WaitForExit()
    Require ($child.ExitCode -eq 0) 'release12_component_action_failed'
}
function Validate-TeamRecord($row,$team,$installationPin) {
    Require ($row.installation_sha256 -ceq $installationPin.sha256 -and $row.store_id -ceq $team.binding.store_id -and $row.registration_sha256 -ceq $team.binding.service_registration.sha256 -and $row.parent_source_sha256 -ceq $team.binding.owned_parent.sha256) 'release12_same_owned_Team_record'
    $id=[Guid]::Empty
    Require ([Guid]::TryParseExact($row.session_id,'D',[ref]$id) -and $id.ToString('D') -ceq $row.session_id) 'release12_owned_session_UUID'
    Require ($row.out_dir -ceq (Join-Path $team.root ('qa-output\team-AMF-ANMF-owned-session-v2\'+$row.session_id))) 'release12_owned_Team_output'
}
function Team-Closed($row) {
    $value=Read-Json (Join-Path $row.out_dir 'completion.json')
    Require ($value.cleanup.cleanup_verified -eq $true -and $value.cleanup.remaining_processes -eq 0 -and $value.port_closed -eq $true -and $value.original_PID_absent -eq $true -and $value.source_post_verified -eq $true) 'release12_Team_cleanup_pending'
}
function Attach-Team($team) {
    $e=$team.binding.existing_service
    Require ($e.mode -ceq 'attach_only_keep_owner') 'release12_existing_Team_attach_only'
    $start=Read-Json (Read-Pin $e.start);$ready=Read-Json (Read-Pin $e.ready)
    $observation=Read-Json (Read-Pin $e.owner_observation)
    $store=Join-Path $team.root ('runtime\team-AMF-ANMF-public-demo-v2\'+$team.binding.store_id)
    $out=Join-Path $team.root ('qa-output\team-AMF-ANMF-owned-session-v2\'+$e.session_id)
    Require ($e.start.path -ceq (Join-Path $out 'start.json') -and $e.ready.path -ceq (Join-Path $out 'ready.json')) 'release12_existing_Team_exact_receipts'
    Require ($start.session_id -ceq $e.session_id -and $ready.session_id -ceq $e.session_id -and $start.store -ceq $store -and $ready.store -ceq $store -and $start.registration.sha256 -ceq $team.binding.service_registration.sha256) 'release12_existing_Team_binding'
    Require ($ready.state -ceq 'owned_Team_server_ready_no_query_started_by_parent' -and $start.host -ceq '127.0.0.1' -and $start.port -eq 8896 -and $ready.listener.is_in_our_private_Job -eq $true -and $start.private_Job.job_assigned_before_resume -eq $true -and $start.private_Job.breakaway_allowed -eq $false -and $start.private_Job.private_job_memory_MiB -eq 8192) 'release12_existing_Team_original_Job_proof'
    Require ($observation.state -ceq 'actual_current_Team_source_owner_process_chain_observed_readonly' -and $observation.source_registration_sha256 -ceq $team.binding.service_registration.sha256 -and $observation.original_ready_privateJob_evidence_reused -eq $true -and $observation.listener_port -eq 8896 -and $observation.listener_PID -eq $ready.listener.pid) 'release12_existing_Team_Root_owner'
    $controllers=@($observation.processes | Where-Object {$_.PID -eq $e.parent_pid})
    Require ($controllers.Count -eq 1) 'release12_existing_Team_exact_controller'
    $controller=$controllers[0]
    Require ($controller.command_matches_Team_session -eq $true -and $controller.owner_sid -ceq $ready.listener.owner_sid -and $e.parent_created_ticks -ceq ([Int64]$controller.created_filetime+[Int64]504911232000000000).ToString() -and (Same-Parent $e)) 'release12_existing_Team_parent_not_live'
    $currentController=Get-Process -Id $e.parent_pid
    $controllerCim=Get-CimInstance Win32_Process -Filter ('ProcessId='+$e.parent_pid)
    $controllerSID=Invoke-CimMethod -InputObject $controllerCim -MethodName GetOwnerSid
    Require ($currentController.Path -ceq $controller.executable -and $controllerCim.ParentProcessId -eq $controller.ParentPID -and $controllerSID.ReturnValue -eq 0 -and $controllerSID.Sid -ceq $controller.owner_sid) 'release12_existing_Team_controller_identity'
    foreach ($identity in @($start.private_Job,$ready.listener)) {
        $process=Get-Process -Id $identity.pid -ErrorAction Stop
        $cim=Get-CimInstance Win32_Process -Filter ('ProcessId='+$identity.pid)
        $sid=Invoke-CimMethod -InputObject $cim -MethodName GetOwnerSid
        Require ($process.StartTime.ToUniversalTime().ToFileTimeUtc() -eq $identity.process_created_filetime -and $sid.ReturnValue -eq 0 -and $sid.Sid -ceq $identity.owner_sid -and $process.ProcessorAffinity.ToInt64() -eq 3) 'release12_existing_Team_process_identity'
        $expectedParent=if ($identity.pid -eq $start.private_Job.pid) {$e.parent_pid} else {$start.private_Job.pid}
        Require ($cim.ParentProcessId -eq $expectedParent) 'release12_existing_Team_parent_chain'
    }
    Require ($ready.listener.launcher_pid -eq $start.private_Job.pid -and $ready.listener.launcher_created_filetime -eq $start.private_Job.process_created_filetime) 'release12_existing_Team_launcher_identity'
    Require ((Get-Process -Id $ready.listener.pid).Path -ceq $ready.listener.executable) 'release12_existing_Team_executable'
    $listeners=@(Get-NetTCPConnection -State Listen -LocalPort 8896 -ErrorAction SilentlyContinue)
    Require ($listeners.Count -eq 1 -and $listeners[0].LocalAddress -ceq '127.0.0.1' -and $listeners[0].OwningProcess -eq $ready.listener.pid) 'release12_existing_Team_exact_listener'
    Require (-not (Test-Path -LiteralPath (Join-Path $out 'STOP')) -and -not (Test-Path -LiteralPath (Join-Path $out 'END_UI_SESSION')) -and -not (Test-Path -LiteralPath (Join-Path $out 'completion.json'))) 'release12_existing_Team_closing_or_closed'
}
function Team-Action([string]$mode,$team,$installationPin) {
    if ($null -ne $team.binding.existing_service) {
        Attach-Team $team
        if ($mode -ceq 'Stop') {Write-Host '기존 관리자 소유 서비스는 유지합니다. / Le service du propriétaire reste actif.';return}
        Start-Process 'http://127.0.0.1:8896/';return
    }
    if (Test-Path -LiteralPath $teamRecordPath) {
        $old=Read-Json $teamRecordPath;Validate-TeamRecord $old $team $installationPin
        if ($mode -ceq 'Stop') {
            if (Same-Parent $old) {
                Require (Test-Path -LiteralPath $old.out_dir -PathType Container) 'release12_Team_output_pending'
                $stop=Join-Path $old.out_dir 'STOP'
                if (-not (Test-Path -LiteralPath $stop)) {New-Json $stop @{purpose='operator_stop_exact_unified_Team_session';session_id=$old.session_id}}
                Write-Host '정리 완료를 기다리세요. / Chờ xác minh thu dọn.'
            } else {Team-Closed $old}
            return
        }
        if (Same-Parent $old) {
            $r=Read-Json (Join-Path $old.out_dir 'ready.json')
            Require ($r.state -ceq 'owned_Team_server_ready_no_query_started_by_parent' -and $r.session_id -ceq $old.session_id -and $r.store -ceq (Join-Path $team.root ('runtime\team-AMF-ANMF-public-demo-v2\'+$team.binding.store_id))) 'release12_exact_existing_Team_ready'
            Start-Process 'http://127.0.0.1:8896/';return
        }
        Team-Closed $old
    } elseif ($mode -ceq 'Stop') {throw 'release12_no_owned_Team_session'}
    $id=[Guid]::NewGuid().ToString('D')
    $teamArguments=@('-B','-X','utf8',$team.parent,'--registration',$team.registration,'--registration-sha256',$team.binding.service_registration.sha256,'--source-sha256',$team.binding.owned_parent.sha256,'--store-id',$team.binding.store_id,'--session-id',$id,'--launch')
    $parent=Start-Process -FilePath $team.python -ArgumentList (($teamArguments | ForEach-Object {Quote $_}) -join ' ') -WorkingDirectory $team.root -PassThru -WindowStyle Hidden
    $row=@{session_id=$id;store_id=$team.binding.store_id;out_dir=(Join-Path $team.root ('qa-output\team-AMF-ANMF-owned-session-v2\'+$id));parent_pid=$parent.Id;parent_created_ticks=$parent.StartTime.ToUniversalTime().Ticks.ToString();installation_sha256=$installationPin.sha256;registration_sha256=$team.binding.service_registration.sha256;parent_source_sha256=$team.binding.owned_parent.sha256}
    if (Test-Path -LiteralPath $teamRecordPath) {Move-Item -LiteralPath $teamRecordPath -Destination (Join-Path $releaseFolder ('previous-Team-'+[Guid]::NewGuid().ToString('D')+'.json'))}
    New-Json $teamRecordPath $row
    for ($i=0;$i -lt 120;$i++) {
        $ready=Join-Path $row.out_dir 'ready.json'
        if (Test-Path -LiteralPath $ready) {
            $r=Read-Json $ready
            Require ($r.state -ceq 'owned_Team_server_ready_no_query_started_by_parent' -and $r.session_id -ceq $id -and $r.store -ceq (Join-Path $team.root ('runtime\team-AMF-ANMF-public-demo-v2\'+$team.binding.store_id))) 'release12_exact_Team_ready'
            Start-Process 'http://127.0.0.1:8896/';return
        }
        Require (Same-Parent $row) 'release12_Team_parent_exited_preserve_record';Start-Sleep -Milliseconds 500
    }
    throw 'release12_Team_pending_use_Stop_no_force'
}
try {
    Require ([string]::IsNullOrEmpty($InstallationRegistration) -or $Action -ceq 'Setup') 'release12_setup_argument_only'
    if ($Action -ceq 'Setup') {Setup $InstallationRegistration;Write-Host '설정 저장 / Đã lưu cài đặt';exit 0}
    Require (Test-Path -LiteralPath $settingsPath) 'release12_run_Setup_first'
    $pin=Read-Json $settingsPath;$binding=Validate-Installation $pin
    if (-not $Product) {
        $choice=Read-Host '1 Thread / 2 Surface / 3 Team AMF·ANMF'
        $Product=switch ($choice) {'1' {'thread'} '2' {'surface'} '3' {'team'} default {throw 'release12_choose_supported_product'}}
    }
    if ($Product -ceq 'team') {Team-Action $Action (Validate-Team $binding.products.team) $pin}
    else {Invoke-Component $Product $Action}
} catch {
    $code=if ($_.Exception.Message -match '^release12_[a-zA-Z_]+$') {$_.Exception.Message} else {'release12_setup_or_entry_failed'}
    Write-Host ('확인 필요 / Cần kiểm tra: '+$code);Read-Host 'Enter';exit 1
}
