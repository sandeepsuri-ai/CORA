param(
    [Parameter(Mandatory = $true)]
    [string]$Path,
    [string]$ReportPath = ""
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
    throw "Video not found: $Path"
}

function Resolve-MediaTool([string]$Name) {
    $command = Get-Command "$Name.exe" -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }

    $link = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\$Name.exe"
    if (Test-Path -LiteralPath $link) { return $link }

    $packageRoot = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages"
    $tool = Get-ChildItem -LiteralPath $packageRoot -Filter "$Name.exe" -File -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($tool) { return $tool.FullName }

    throw "$Name is required. Install Gyan.FFmpeg.Essentials with WinGet."
}

$ffprobe = Resolve-MediaTool "ffprobe"
$resolvedPath = (Resolve-Path -LiteralPath $Path).Path
$probeJson = & $ffprobe -v error -show_entries "format=filename,format_name,duration,size,bit_rate:stream=index,codec_type,codec_name,width,height,display_aspect_ratio,bit_rate,sample_rate,channels" -of json -- $resolvedPath
if ($LASTEXITCODE -ne 0) {
    throw "ffprobe failed for $resolvedPath"
}

$probe = $probeJson | ConvertFrom-Json
$videoStream = @($probe.streams | Where-Object codec_type -eq "video") | Select-Object -First 1
$audioStreams = @($probe.streams | Where-Object codec_type -eq "audio")
$file = Get-Item -LiteralPath $resolvedPath
$durationSeconds = [double]$probe.format.duration
$sizeBytes = [int64]$probe.format.size
$sizeMegabytes = $sizeBytes / 1MB
$videoBitrate = if ($videoStream.bit_rate) { [double]$videoStream.bit_rate } else { [double]$probe.format.bit_rate }
$aspectRatio = if ($videoStream.display_aspect_ratio) { $videoStream.display_aspect_ratio } else { "{0}:{1}" -f $videoStream.width, $videoStream.height }

$checks = [ordered]@{
    Filename = [pscustomobject]@{ Required = "Letters/numbers only"; Actual = $file.Name; Pass = ($file.BaseName -match '^[A-Za-z0-9]+$') }
    Format = [pscustomobject]@{ Required = "MP4 preferred"; Actual = $probe.format.format_name; Pass = ($file.Extension -ieq '.mp4' -and $probe.format.format_name -match 'mp4') }
    Duration = [pscustomobject]@{ Required = "<=120 seconds"; Actual = ("{0:N3} seconds" -f $durationSeconds); Pass = ($durationSeconds -le 120.0) }
    AspectRatio = [pscustomobject]@{ Required = "16:9"; Actual = $aspectRatio; Pass = (($videoStream.width * 9) -eq ($videoStream.height * 16)) }
    Resolution = [pscustomobject]@{ Required = "1920x1080 ideal"; Actual = ("{0}x{1}" -f $videoStream.width, $videoStream.height); Pass = ($videoStream.width -eq 1920 -and $videoStream.height -eq 1080) }
    FileSize = [pscustomobject]@{ Required = "<=100 MB"; Actual = ("{0:N2} MB" -f $sizeMegabytes); Pass = ($sizeBytes -le 100MB) }
    VideoCodec = [pscustomobject]@{ Required = "H.264 preferred"; Actual = $videoStream.codec_name; Pass = ($videoStream.codec_name -eq 'h264') }
    VideoBitrate = [pscustomobject]@{ Required = "Approximately 3000 kbps or greater"; Actual = ("{0:N0} kbps" -f ($videoBitrate / 1000)); Pass = ($videoBitrate -ge 3000000) }
    AudioPresent = [pscustomobject]@{ Required = "Yes"; Actual = if ($audioStreams.Count) { "$($audioStreams.Count) stream(s): $($audioStreams.codec_name -join ', ')" } else { "No" }; Pass = ($audioStreams.Count -gt 0) }
}

$rows = foreach ($entry in $checks.GetEnumerator()) {
    [pscustomobject]@{
        Check = $entry.Key
        Required = $entry.Value.Required
        Actual = $entry.Value.Actual
        Status = if ($entry.Value.Pass) { "PASS" } else { "FAIL" }
    }
}

$rows | Format-Table -AutoSize
$failed = @($rows | Where-Object Status -eq "FAIL")

if ($ReportPath) {
    $reportLines = @(
        "# CORA Automatic Media Inspection",
        "",
        "**File:** ``$($file.Name)``  ",
        "**Checked:** $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss K')  ",
        "**Overall:** $(if ($failed.Count -eq 0) { 'PASS' } else { 'FAIL' })",
        "",
        "| Check | Required | Actual | Status |",
        "| --- | --- | --- | --- |"
    )
    foreach ($row in $rows) {
        $reportLines += "| $($row.Check) | $($row.Required) | $($row.Actual) | $($row.Status) |"
    }
    $reportLines += ""
    $reportLines += "Audio clarity, caption accuracy, privacy, copyright, and evidence alignment require manual review."
    Set-Content -LiteralPath $ReportPath -Value $reportLines -Encoding utf8
}

if ($failed.Count -gt 0) {
    Write-Error "Upload validation failed: $($failed.Check -join ', ')"
    exit 1
}

Write-Host "Automatic upload validation passed. Complete the manual review before approval."