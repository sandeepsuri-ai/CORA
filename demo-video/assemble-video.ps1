param(
    [string]$OutputPath = "$PSScriptRoot\exports\CORAHackathonDemo2026.mp4",
    [switch]$SkipCaptions
)

$ErrorActionPreference = "Stop"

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

$ffmpeg = Resolve-MediaTool "ffmpeg"
$clips = @(
    "$PSScriptRoot\rawclips\01WebsiteOverview.webm",
    "$PSScriptRoot\rawclips\02LiveVerifiedRequest.webm",
    "$PSScriptRoot\rawclips\03QualityEscalation.webm",
    "$PSScriptRoot\rawclips\04LiveContextOptimization.webm",
    "$PSScriptRoot\rawclips\05BenchmarkAndGovernance.webm",
    "$PSScriptRoot\rawclips\06Integrations.webm",
    "$PSScriptRoot\rawclips\07VSCodeMCPAgent.webm",
    "$PSScriptRoot\rawclips\08ProductClose.webm"
)
$narration = "$PSScriptRoot\rawclips\CORANarrationDraft.wav"
$captions = "$PSScriptRoot\captions\CORADemo.srt"

foreach ($path in @($clips) + @($narration, $captions)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing input: $path" }
}

New-Item -ItemType Directory -Path (Split-Path -Parent $OutputPath) -Force | Out-Null

$filterParts = @(
    "[0:v]trim=start=4.4:duration=10,setpts=PTS-STARTPTS,fps=30,setsar=1[v0]",
    "[1:v]trim=start=12:duration=12.32,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=7.68,fps=30,setsar=1[v1]",
    "[2:v]trim=start=11:duration=18,setpts=PTS-STARTPTS,fps=30,setsar=1[v2]",
    "[3:v]trim=start=14:duration=9.68,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=5.32,fps=30,setsar=1[v3]",
    "[4:v]trim=start=16:duration=11.44,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=5.56,fps=30,setsar=1[v4]",
    "[5:v]trim=start=8:duration=12,setpts=PTS-STARTPTS,fps=30,setsar=1[v5]",
    "[6:v]trim=duration=10.433,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=0.567,scale=2048:1152,crop=1920:1080:x='min((iw-ow)*t/11,iw-ow)':y=36,fps=30,setsar=1[v6]",
    "[7:v]trim=start=3.48:duration=12,setpts=PTS-STARTPTS,fps=30,setsar=1[v7]",
    "[v0][v1][v2][v3][v4][v5][v6][v7]concat=n=8:v=1:a=0[vcat]"
)

$filterParts += "[vcat]null[vout]"

$arguments = @()
foreach ($clip in $clips) { $arguments += @('-i', $clip) }
$arguments += @('-i', $narration)
if (-not $SkipCaptions) { $arguments += @('-i', $captions) }
$arguments += @(
    '-filter_complex', ($filterParts -join ';'),
    '-map', '[vout]',
    '-map', '8:a:0',
    '-c:v', 'libx264',
    '-preset', 'medium',
    '-profile:v', 'high',
    '-pix_fmt', 'yuv420p',
    '-b:v', '4000k',
    '-minrate', '4000k',
    '-maxrate', '4000k',
    '-bufsize', '8000k',
    '-x264-params', 'nal-hrd=cbr:force-cfr=1:filler=1',
    '-r', '30',
    '-c:a', 'aac',
    '-b:a', '192k',
    '-ar', '48000',
    '-ac', '2'
)
if (-not $SkipCaptions) {
    $arguments += @(
        '-map', '9:s:0',
        '-c:s', 'mov_text',
        '-metadata:s:s:0', 'language=eng'
    )
}
$arguments += @(
    '-movflags', '+faststart',
    '-t', '115',
    '-y',
    $OutputPath
)

& $ffmpeg -hide_banner -loglevel warning @arguments
if ($LASTEXITCODE -ne 0) { throw "Video assembly failed." }

Write-Output "Created $OutputPath"