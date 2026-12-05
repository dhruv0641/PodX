# Download the matching Kokoro v1.0 model and voice bank from the official ONNX release.
$root = Split-Path -Parent $PSScriptRoot
$modelDirectory = Join-Path $root 'models\kokoro'
New-Item -ItemType Directory -Force -Path $modelDirectory | Out-Null

$assets = @(
    @{
        Name = 'kokoro-v1.0.onnx'
        Hash = 'beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a'
    },
    @{
        Name = 'voices-v1.0.bin'
        Hash = 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'
    }
)
$release = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1'
foreach ($asset in $assets) {
    $destination = Join-Path $modelDirectory $asset.Name
    if ((Test-Path -LiteralPath $destination) -and
        (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLower() -eq $asset.Hash) {
        Write-Host "$($asset.Name): checksum verified"
        continue
    }
    $temporary = "$destination.download"
    Invoke-WebRequest -Uri "$release/$($asset.Name)" -OutFile $temporary
    $actual = (Get-FileHash -LiteralPath $temporary -Algorithm SHA256).Hash.ToLower()
    if ($actual -ne $asset.Hash) {
        throw "$($asset.Name) checksum mismatch: $actual"
    }
    Move-Item -LiteralPath $temporary -Destination $destination -Force
    Write-Host "$($asset.Name): downloaded and verified"
}
