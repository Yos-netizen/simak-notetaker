# Membangun folder program Simak (dist\Simak) dengan PyInstaller. Jalankan dari folder Notula.
$ErrorActionPreference = "Stop"
.\.venv\Scripts\python.exe -m PyInstaller pemasang\Simak.spec --noconfirm --distpath pemasang\hasil --workpath pemasang\kerja

& "$env:LOCALAPPDATA\Programs\Inno\ISCC.exe" pemasang\Simak.iss
