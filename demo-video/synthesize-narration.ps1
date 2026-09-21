param(
    [string]$VoiceName = "Microsoft Zira Desktop",
    [string]$OutputPath = "$PSScriptRoot\rawclips\CORANarrationDraft.wav"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech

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
$ffprobe = Resolve-MediaTool "ffprobe"
$scenes = @(
    [pscustomobject]@{ Rate = 0; Target = 10; Text = "Meet CORA, an AI inference control plane for teams that need lower model cost without silently trading away answer quality." },
    [pscustomobject]@{ Rate = 1; Target = 20; Text = "In the Playground, a developer types a support request and runs it live. CORA analyzes the task, compares eligible models, and selects the smallest capable tier. It executes and verifies the answer. The result shows quality, tokens, latency, estimated cost, and the premium-model comparison." },
    [pscustomobject]@{ Rate = -2; Target = 18; Text = "Harder work follows a different path. When the first model fails a required check, CORA keeps that attempt in the receipt, escalates within policy, and returns only the verified response." },
    [pscustomobject]@{ Rate = 0; Target = 15; Text = "Context is governed too. CORA detects structured data, removes safe redundancy locally, and reports the token change and information risk, while preserving reversible evidence under the selected privacy policy." },
    [pscustomobject]@{ Rate = 3; Target = 17; Text = "Then the evidence view makes the economics explicit. On CORA's frozen simulated benchmark, five cheaper candidates required paid fallbacks. With every candidate, verification, retry, and fallback included, modeled cost per verified successful task fell 26.78 percent with zero final quality regression." },
    [pscustomobject]@{ Rate = 0; Target = 12; Text = "Teams can adopt CORA through an OpenAI-compatible API, typed Python and TypeScript SDKs, provider-neutral model tiers, governance controls, or MCP." },
    [pscustomobject]@{ Rate = 1; Target = 11; Text = "Inside VS Code, the real CORA custom agent is restricted to CORA MCP tools. It submits work to the same control plane and must report returned telemetry without inventing savings." },
    [pscustomobject]@{ Rate = 2; Target = 12; Text = "These are simulated results, not customer invoices. CORA turns model choice into an explainable policy: optimize context, route intelligently, verify every answer, and account for the whole inference path." }
)

$temporaryDirectory = Join-Path $env:TEMP "cora-narration-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $temporaryDirectory | Out-Null

try {
    $synthesizer = [System.Speech.Synthesis.SpeechSynthesizer]::new()
    try {
        $synthesizer.SelectVoice($VoiceName)
        $synthesizer.Volume = 100

        $paddedFiles = @()
        for ($index = 0; $index -lt $scenes.Count; $index++) {
            $scene = $scenes[$index]
            $rawPath = Join-Path $temporaryDirectory "scene-$($index + 1)-raw.wav"
            $paddedPath = Join-Path $temporaryDirectory "scene-$($index + 1)-padded.wav"
            $synthesizer.Rate = $scene.Rate
            $synthesizer.SetOutputToWaveFile($rawPath)
            $synthesizer.Speak($scene.Text)
            $synthesizer.SetOutputToNull()

            & $ffmpeg -hide_banner -loglevel error -y -i $rawPath -af "apad" -t $scene.Target -ar 48000 -ac 1 -c:a pcm_s16le $paddedPath
            if ($LASTEXITCODE -ne 0) { throw "Failed to time narration scene $($index + 1)." }
            $paddedFiles += $paddedPath
        }
    }
    finally {
        $synthesizer.Dispose()
    }

    $concatPath = Join-Path $temporaryDirectory "concat.txt"
    $concatLines = $paddedFiles | ForEach-Object { "file '$($_ -replace "'", "'\''")'" }
    Set-Content -LiteralPath $concatPath -Value $concatLines -Encoding utf8
    New-Item -ItemType Directory -Path (Split-Path -Parent $OutputPath) -Force | Out-Null
    & $ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -i $concatPath -ar 48000 -ac 1 -c:a pcm_s16le $OutputPath
    if ($LASTEXITCODE -ne 0) { throw "Failed to assemble narration." }

    $duration = [double](& $ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 -- $OutputPath)
    if ([math]::Abs($duration - 115.0) -gt 0.02) {
        throw "Narration duration is $duration seconds; expected 115 seconds."
    }

    Write-Output "Created $OutputPath"
    Write-Output "Voice=$VoiceName DurationSeconds=$duration SampleRate=48000 Channels=1"
}
finally {
    Remove-Item -LiteralPath $temporaryDirectory -Recurse -Force -ErrorAction SilentlyContinue
}