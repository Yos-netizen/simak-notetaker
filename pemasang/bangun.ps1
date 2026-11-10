# Membangun folder program Simak (dist\Simak) dengan PyInstaller, lalu pemasangnya dengan Inno Setup.
# Jalankan dari folder Notula. Dipakai juga oleh build otomatis di GitHub (.github\workflows\bangun-exe.yml).
$ErrorActionPreference = "Stop"
.\.venv\Scripts\python.exe -m PyInstaller pemasang\Simak.spec --noconfirm --distpath pemasang\hasil --workpath pemasang\kerja
if ($LASTEXITCODE -ne 0) { throw "PyInstaller gagal (kode $LASTEXITCODE)" }

# Inno Setup bisa ada di beberapa tempat: variabel ISCC, pemasangan per pengguna (laptop pemilik), atau Program Files (GitHub)
$iscc = @($env:ISCC, "$env:LOCALAPPDATA\Programs\Inno\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe") |
    Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $iscc) { throw "ISCC.exe (Inno Setup) tidak ditemukan. Pasang Inno Setup 6 atau isi variabel ISCC." }
& $iscc pemasang\Simak.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup gagal (kode $LASTEXITCODE)" }
