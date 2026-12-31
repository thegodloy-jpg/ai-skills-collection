[CmdletBinding(DefaultParameterSetName='Forward')]
param(
    [Parameter(Mandatory, ParameterSetName='Forward')][string]$Executable,
    [Parameter(Mandatory, ParameterSetName='Forward')][string]$ScriptPath,
    [Parameter(Mandatory, ParameterSetName='Forward')][System.Collections.IDictionary]$BoundParameters,
    [Parameter(Mandatory, ParameterSetName='Run')][string]$RequestPath
)
$ErrorActionPreference = 'Stop'

if ($PSCmdlet.ParameterSetName -eq 'Run') {
    $request = Import-Clixml -LiteralPath $RequestPath
    $parameters = $request.Parameters
    & $request.Script @parameters
    return
}

# Native Windows quoting cannot round-trip every quoted header or empty argument.
# Forward only caller-bound parameters so the entry point retains its own defaults.
$parameters = @{}
foreach ($entry in $BoundParameters.GetEnumerator()) {
    if ($entry.Value -is [System.Management.Automation.SwitchParameter]) {
        $parameters[$entry.Key] = [bool]$entry.Value
    } else {
        $parameters[$entry.Key] = $entry.Value
    }
}
$requestPath = Join-Path ([IO.Path]::GetTempPath()) ('perf-excel-' + [Guid]::NewGuid().ToString('N') + '.clixml')
try {
    @{Script=$ScriptPath; Parameters=$parameters} | Export-Clixml -LiteralPath $requestPath
    & $Executable -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $PSCommandPath -RequestPath $requestPath
    if ($LASTEXITCODE -ne 0) { throw "PowerShell Excel worker exited with code $LASTEXITCODE." }
} finally {
    if ([IO.File]::Exists($requestPath)) { [IO.File]::Delete($requestPath) }
}
