[CmdletBinding()]
param(
    [ValidateRange(1, 95)]
    [int]$TargetPercentPerWorker,

    [ValidateRange(1, 1800)]
    [int]$DurationSec,

    [ValidateRange(1, 8)]
    [int]$Workers = 1
)

# Run this from the Windows session under test. Each child powershell.exe
# inherits the caller's SessionId, so session-level CPU monitoring includes it.
$deadline = [DateTime]::UtcNow.AddSeconds($DurationSec)
$logicalCpus = [Math]::Max([Environment]::ProcessorCount, 1)
$expectedSessionPercent = $TargetPercentPerWorker * $Workers / $logicalCpus
$workerTemplate = @'
$deadline = [DateTime]::Parse('__DEADLINE__', [Globalization.CultureInfo]::InvariantCulture,
    [Globalization.DateTimeStyles]::RoundtripKind)
$targetPercent = __TARGET_PERCENT__
$cycleMilliseconds = 200
$busyMilliseconds = [Math]::Max(1, [Math]::Round($cycleMilliseconds * $targetPercent / 100.0))
$idleMilliseconds = $cycleMilliseconds - $busyMilliseconds
$value = 17.0
while ([DateTime]::UtcNow -lt $Deadline) {
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    while ($watch.ElapsedMilliseconds -lt $busyMilliseconds -and [DateTime]::UtcNow -lt $Deadline) {
        $value = [Math]::Sqrt($value * 1.0000001 + 3.1415926)
    }
    if ($idleMilliseconds -gt 0) {
        Start-Sleep -Milliseconds $idleMilliseconds
    }
}
'@
$workerScript = $workerTemplate.Replace('__DEADLINE__', $deadline.ToString('o')).Replace(
    '__TARGET_PERCENT__', [string]$TargetPercentPerWorker
)
$encodedWorker = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($workerScript))
$workerArguments = @(
    '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
    '-EncodedCommand', $encodedWorker
)
$processes = @()

try {
    Write-Host ("CPU 负载开始 | 每 worker {0}% | worker {1} | 持续 {2}s | " +
                "预计会话 CPU {3:N1}%（{4} 核）" -f $TargetPercentPerWorker, $Workers,
                $DurationSec, $expectedSessionPercent, $logicalCpus)
    for ($index = 1; $index -le $Workers; $index++) {
        $processes += Start-Process -FilePath 'powershell.exe' -ArgumentList $workerArguments `
            -WindowStyle Hidden -PassThru
    }
    while ([DateTime]::UtcNow -lt $deadline -and @($processes | Where-Object { -not $_.HasExited }).Count -gt 0) {
        Start-Sleep -Seconds 1
    }
}
finally {
    $processes | Where-Object { -not $_.HasExited } | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host 'CPU 负载结束'
}
