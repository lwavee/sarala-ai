$ErrorActionPreference = 'Stop'
$backendDir = (Resolve-Path (Join-Path $PSScriptRoot '../backend')).Path
$scratchDir = Join-Path $backendDir 'venv'
$frontendDir = (Resolve-Path (Join-Path $backendDir '../frontend')).Path
$runtimeDir = Join-Path $scratchDir 'sarala-ollama'

foreach ($port in 11434, 18008, 13000) {
    $probe = [System.Net.Sockets.TcpClient]::new()
    try {
        try { $probe.Connect('127.0.0.1', $port) } catch [System.Net.Sockets.SocketException] {}
        if ($probe.Connected) { throw "Local preview port $port is already in use." }
    } finally {
        $probe.Dispose()
    }
}

foreach ($key in 'MONGODB_URI','SUPABASE_URL','SUPABASE_SERVICE_ROLE_KEY','SUPABASE_KEY') {
    Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue
}
$env:PYTHON_DOTENV_DISABLED = '1'
$env:PYTHONUTF8 = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
$env:FRONTEND_URL = 'http://127.0.0.1:13000'
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:18008'
$env:LOCAL_STORAGE_DIR = Join-Path $scratchDir 'sarala-preview-uploads'
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
$env:OLLAMA_KEEP_ALIVE = '60s'
$env:OLLAMA_MODELS = Join-Path $runtimeDir 'models'
$env:SARALA_OLLAMA_MODEL = 'llama3.2:1b-instruct-q4_K_M'
$env:SARALA_OLLAMA_EMBEDDING_MODEL = 'all-minilm:l6-v2'
$env:SARALA_LOCAL_ONLY = '1'
$env:SARALA_DESKTOP_ORIGIN = $env:FRONTEND_URL
$env:SARALA_DESKTOP_TOKEN = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))

$children = @()
$ready = $false
try {
    $children += Start-Process -FilePath (Join-Path $runtimeDir 'ollama.exe') -ArgumentList 'serve' -WorkingDirectory $runtimeDir -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $scratchDir 'preview-ollama.out.log') -RedirectStandardError (Join-Path $scratchDir 'preview-ollama.err.log')
    $children += Start-Process -FilePath (Join-Path $scratchDir 'Scripts/python.exe') -ArgumentList '-m','uvicorn','web.app:app','--host','127.0.0.1','--port','18008' -WorkingDirectory $backendDir -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $scratchDir 'preview-backend.out.log') -RedirectStandardError (Join-Path $scratchDir 'preview-backend.err.log')
    $children += Start-Process -FilePath (Get-Command node -ErrorAction Stop).Source -ArgumentList 'node_modules/next/dist/bin/next','dev','--hostname','127.0.0.1','--port','13000' -WorkingDirectory $frontendDir -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $scratchDir 'preview-frontend.out.log') -RedirectStandardError (Join-Path $scratchDir 'preview-frontend.err.log')

    $deadline = (Get-Date).AddSeconds(90)
    $backendReady = $false
    while ((Get-Date) -lt $deadline) {
        if ($children | Where-Object HasExited) { throw 'A preview process exited during startup.' }
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:18008/api/ai/health' -TimeoutSec 2
            if ($health.local_only -and $health.providers.ollama) {
                $backendReady = $true
                break
            }
        } catch {}
        Start-Sleep -Milliseconds 500
    }
    if (-not $backendReady) { throw 'The preview backend or local model did not become ready.' }

    $chatBody = @{message='What planet do humans live on? Answer in English.'} | ConvertTo-Json -Compress
    $result = Invoke-RestMethod 'http://127.0.0.1:18008/chat' -Method Post -ContentType 'application/json' -Body $chatBody -TimeoutSec 80
    if ($result.server_voice_enabled -ne $false -or $null -ne $result.audio_url -or $result.response -notmatch 'Earth') {
        throw 'The preview failed local-only text verification.'
    }
    $voiceHealth = Invoke-RestMethod 'http://127.0.0.1:18008/voice/health' -TimeoutSec 5
    if ($voiceHealth.status -ne 'disabled') { throw 'The cloud voice guard is inactive.' }
    $frontend = Invoke-WebRequest 'http://127.0.0.1:13000/chatbot' -TimeoutSec 75
    if ($frontend.StatusCode -ne 200 -or ($children | Where-Object HasExited)) {
        throw 'The preview frontend did not become ready.'
    }
    $children.Id | Set-Content -LiteralPath (Join-Path $scratchDir 'preview-pids.txt')
    $ready = $true
    Write-Output 'Local Sarala preview ready at http://127.0.0.1:13000/chatbot.'
    Write-Output "Local text response: $($result.response)"
    Write-Output 'Cloud model routing and server speech are disabled.'
} finally {
    if (-not $ready) {
        foreach ($child in $children) {
            if (-not $child.HasExited) { Stop-Process -Id $child.Id }
        }
    }
}
