$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw '请先运行 python -m venv .venv 并安装 requirements-build.txt'
}

$bits = & $python -c 'import sys; print(64 if sys.maxsize > 2**32 else 32)'
if ($bits -ne '64') { throw '必须使用 Windows x64 Python 构建' }

& $python character_assets.py
if ($LASTEXITCODE) { throw '素材检查失败' }
& $python -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name LittleComet --distpath build\dist --workpath build\work `
    --add-data "$PSScriptRoot/assets/portraits/illustrated.png:assets/portraits" `
    --add-data "$PSScriptRoot/assets/portraits/poses.png:assets/portraits" `
    --add-data "$PSScriptRoot/assets/portraits/accessories.png:assets/portraits" `
    --add-data "$PSScriptRoot/assets/huling/idle.png:assets/huling" `
    --add-data "$PSScriptRoot/assets/huling/poses.png:assets/huling" `
    --add-data "$PSScriptRoot/assets/portraits/actions.png:assets/portraits" `
    --add-data "$PSScriptRoot/assets/portraits/walk.gif:assets/portraits" `
    --add-data "$PSScriptRoot/assets/huling/actions.png:assets/huling" `
    --add-data "$PSScriptRoot/assets/huling/walk.gif:assets/huling" `
    --specpath build main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller 构建失败' }

$compiler = Join-Path $PSScriptRoot 'build\tools\Inno\ISCC.exe'
if (-not (Test-Path -LiteralPath $compiler)) {
    $compiler = (Get-Command ISCC.exe -ErrorAction SilentlyContinue |
                 Select-Object -First 1 -ExpandProperty Source)
}
if (-not $compiler) {
    $compiler = @('C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
                  'C:\Program Files\Inno Setup 6\ISCC.exe') |
                Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $compiler) { throw '未找到 Inno Setup 6 的 ISCC.exe' }
& $compiler installer.iss
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup 构建失败' }
Write-Host 'Installer built in release'
