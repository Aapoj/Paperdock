# Build a portable Windows distribution in the project directory.
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
$priorCache = $env:PYINSTALLER_CONFIG_DIR
try {
    $env:PYINSTALLER_CONFIG_DIR = Join-Path $PSScriptRoot 'buildcache'
    $options = @(
        '--noconfirm', '--clean', '--onedir', '--windowed',
        '--name', 'Paperdock', '--icon', 'src/Paperdock.ico',
        '--add-data', 'src/tessdata;tessdata',
        '--distpath', 'dist', '--workpath', 'build', '--specpath', '.',
        '--collect-binaries', 'pymupdf'
    )
    foreach ($module in @('scipy','numpy','pandas','matplotlib','tkinter','IPython',
        'PyQt5.QtWebEngine','torch','cv2','pyside6','pytest','jupyter','setuptools')) {
        $options += @('--exclude-module', $module)
    }
    python -m PyInstaller @options src/paperdock.py
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
    $program = Join-Path $PSScriptRoot 'dist\Paperdock\Paperdock.exe'
    $test = Start-Process -FilePath $program -ArgumentList '--self-test' -PassThru -Wait -WindowStyle Hidden
    if ($test.ExitCode -ne 0) { throw "Packaged self-test failed ($($test.ExitCode))." }
    python tools/package.py
    if ($LASTEXITCODE -ne 0) { throw 'Archive creation failed.' }
} finally {
    $env:PYINSTALLER_CONFIG_DIR = $priorCache
    Pop-Location
}
