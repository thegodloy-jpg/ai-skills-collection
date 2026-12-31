<#
.SYNOPSIS
Manage the Windows review schedule for one long-task directory.

.DESCRIPTION
Plan shows the task XML. Register installs or replaces the schedule. Status
reports its state and last result. Disable pauses future launches. Remove
unregisters the schedule. Register, Disable, and Remove support -WhatIf.

The schedule uses the signed-in Windows account and reads the task's review
interval through taskctl.py. Its first launch is one interval after registration
by default. The review runner decides whether a checkpoint needs an API call.

.PARAMETER TaskDir
Task directory supplied to reviewctl.py. The normalized absolute path determines
the scheduled task name. Use the same path to query or remove the schedule.

.PARAMETER PythonPath
Optional explicit path to python.exe. Otherwise, resolve python.exe on PATH at
registration time and save its absolute path in the scheduled action.

.PARAMETER StartAt
Optional local time of the first run. Subsequent runs use the task card interval.

.EXAMPLE
.\schedule-review.ps1 -Action Plan -TaskDir 'F:\experiments\run one'

.EXAMPLE
.\schedule-review.ps1 -Action Register -TaskDir 'F:\experiments\run one' -WhatIf
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateSet('Plan', 'Register', 'Status', 'Disable', 'Remove')]
    [string] $Action = 'Plan',

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string] $TaskDir,

    [string] $PythonPath,

    [Nullable[datetime]] $StartAt
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-AbsoluteFileSystemPath([string] $Path) {
    $provider = $null
    $drive = $null
    $resolved = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath(
        $Path, [ref] $provider, [ref] $drive)
    if ($provider.Name -ne 'FileSystem') {
        throw "Expected a filesystem path: $Path"
    }
    return [IO.Path]::GetFullPath($resolved)
}

function Get-ReviewTaskName([string] $Path) {
    $root = [IO.Path]::GetPathRoot($Path)
    if ($Path.Length -gt $root.Length) {
        $Path = $Path.TrimEnd('\', '/')
    }
    $hash = [Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($Path.ToUpperInvariant())
        $hex = [BitConverter]::ToString($hash.ComputeHash($bytes)).Replace('-', '')
        return 'Codex-LongTaskReview-' + $hex.Substring(0, 24).ToLowerInvariant()
    }
    finally {
        $hash.Dispose()
    }
}

function ConvertTo-WindowsArgument([string] $Argument) {
    # The receiving process splits this command line using Windows quoting rules.
    $escaped = $Argument -replace '(\\*)"', '$1$1\"'
    $escaped = $escaped -replace '(\\+)$', '$1$1'
    return '"' + $escaped + '"'
}

function Get-ReviewPython {
    if ([string]::IsNullOrWhiteSpace($PythonPath)) {
        return (Get-Command python.exe -CommandType Application -ErrorAction Stop |
            Select-Object -First 1).Source
    }
    $python = Get-AbsoluteFileSystemPath $PythonPath
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw "Python executable does not exist: $python"
    }
    return $python
}

function Get-ReviewInterval([string] $Directory, [string] $Python) {
    if (-not (Test-Path -LiteralPath (Join-Path $Directory 'state.json') -PathType Leaf)) {
        throw "Initialize the task with taskctl.py before planning or registering its schedule."
    }
    $skillsRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
    $taskCli = Join-Path $skillsRoot 'long-task-control/scripts/taskctl.py'
    if (-not (Test-Path -LiteralPath $taskCli -PathType Leaf)) {
        throw "Task control CLI does not exist: $taskCli"
    }
    $reply = & $Python -B -X utf8 $taskCli status --task-dir $Directory | Out-String
    if ($LASTEXITCODE -ne 0) {
        throw "Could not read the task card with taskctl.py (exit $LASTEXITCODE)."
    }
    $task = ConvertFrom-Json -InputObject $reply
    return [int]$task.contract.review_interval_minutes
}

function Get-ReviewScheduleXml([string] $Name, [string] $Directory) {
    $python = Get-ReviewPython
    $interval = Get-ReviewInterval $Directory $python
    $duration = [Xml.XmlConvert]::ToString([TimeSpan]::FromMinutes($interval))
    $firstRun = if ($null -ne $StartAt) { $StartAt } else { (Get-Date).AddMinutes($interval).AddSeconds(1) }
    $runner = Join-Path $PSScriptRoot 'reviewctl.py'
    if ($Action -eq 'Register' -and -not $WhatIfPreference -and
        -not (Test-Path -LiteralPath $runner -PathType Leaf)) {
        throw "Review runner does not exist: $runner"
    }
    $argumentLine = '-B -X utf8 ' + (ConvertTo-WindowsArgument $runner) +
        ' run --task-dir ' + (ConvertTo-WindowsArgument $Directory) + ' --trigger timer'
    $arguments = [Security.SecurityElement]::Escape($argumentLine)
    $command = [Security.SecurityElement]::Escape($python)
    $workingDirectory = [Security.SecurityElement]::Escape($PSScriptRoot)
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $start = $firstRun.ToString("yyyy-MM-dd'T'HH:mm:ss", [Globalization.CultureInfo]::InvariantCulture)

    return @"
<?xml version="1.0"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Check one Codex long task at its configured review interval.</Description>
    <URI>\$Name</URI>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <StartBoundary>$start</StartBoundary>
      <Repetition>
        <Interval>$duration</Interval>
      </Repetition>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="ReviewUser">
      <UserId>$sid</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <WakeToRun>false</WakeToRun>
    <Enabled>true</Enabled>
    <ExecutionTimeLimit>PT10M</ExecutionTimeLimit>
  </Settings>
  <Actions Context="ReviewUser">
    <Exec>
      <Command>$command</Command>
      <Arguments>$arguments</Arguments>
      <WorkingDirectory>$workingDirectory</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"@
}

function Get-ReviewScheduledTask([string] $Name) {
    try {
        Get-ScheduledTask -TaskPath '\' -TaskName $Name -ErrorAction Stop
    }
    catch {
        if ($_.FullyQualifiedErrorId -notlike 'CmdletizationQuery_NotFound,*') {
            throw
        }
    }
}

function Show-ReviewScheduleStatus([string] $Name, [string] $Directory) {
    $scheduled = Get-ReviewScheduledTask $Name
    if ($null -eq $scheduled) {
        [pscustomobject] @{ TaskName = $Name; Registered = $false }
        return
    }
    $info = Get-ScheduledTaskInfo -InputObject $scheduled
    $trigger = $scheduled.Triggers | Select-Object -First 1
    $registeredMinutes = if ($trigger -and $trigger.Repetition -and $trigger.Repetition.Interval) {
        [Xml.XmlConvert]::ToTimeSpan($trigger.Repetition.Interval).TotalMinutes
    }
    $configuredMinutes = $null
    $configurationError = $null
    try {
        $registeredAction = $scheduled.Actions | Select-Object -First 1
        $configuredMinutes = Get-ReviewInterval $Directory $registeredAction.Execute
    }
    catch {
        $configurationError = $_.Exception.Message
    }
    $scheduleMatches = if ($null -ne $configuredMinutes) { $configuredMinutes -eq $registeredMinutes }
    [pscustomobject] @{
        TaskName = $Name
        Registered = $true
        State = $scheduled.State
        LastRunTime = $info.LastRunTime
        LastTaskResult = $info.LastTaskResult
        NextRunTime = $info.NextRunTime
        ReviewIntervalMinutes = $configuredMinutes
        RegisteredIntervalMinutes = $registeredMinutes
        ScheduleMatches = $scheduleMatches
        ConfigurationError = $configurationError
    }
}

$directory = Get-AbsoluteFileSystemPath $TaskDir
$taskName = Get-ReviewTaskName $directory

switch ($Action) {
    'Plan' {
        Get-ReviewScheduleXml $taskName $directory
    }
    'Register' {
        $xml = Get-ReviewScheduleXml $taskName $directory
        if ($WhatIfPreference) {
            Write-Output $xml
        }
        if ($PSCmdlet.ShouldProcess($taskName, 'Register the configured review schedule')) {
            Register-ScheduledTask -TaskPath '\' -TaskName $taskName -Xml $xml -Force | Out-Null
            Show-ReviewScheduleStatus $taskName $directory
        }
    }
    'Status' {
        Show-ReviewScheduleStatus $taskName $directory
    }
    'Disable' {
        $scheduled = Get-ReviewScheduledTask $taskName
        if ($null -ne $scheduled -and $PSCmdlet.ShouldProcess($taskName, 'Disable review schedule')) {
            Disable-ScheduledTask -InputObject $scheduled | Out-Null
        }
        Show-ReviewScheduleStatus $taskName $directory
    }
    'Remove' {
        $scheduled = Get-ReviewScheduledTask $taskName
        if ($null -ne $scheduled -and $PSCmdlet.ShouldProcess($taskName, 'Remove review schedule')) {
            Unregister-ScheduledTask -InputObject $scheduled -Confirm:$false
        }
        Show-ReviewScheduleStatus $taskName $directory
    }
}
