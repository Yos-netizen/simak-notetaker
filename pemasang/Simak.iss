; Pemasang Simak. Dibangun lewat pemasang\bangun.ps1. Tanpa tanda tangan digital, jadi Windows menampilkan SmartScreen.
; Dipasang per pengguna (tanpa administrator). Data rapat ada di %LOCALAPPDATA%\Simak dan TIDAK dihapus oleh uninstaller.

#define Versi "0.13.1"
; Identitas Simak di Windows untuk notifikasi dan taskbar. Harus sama dengan AUMID di notula\identitas.py.
#define Aumid "YSB.OAA.Simak"

; Komponen "mesin cepat" hanya ada bila OpenVINO ikut dibungkus (edisi ringkas tanpa OpenVINO tidak menampilkan pilihannya).
#if DirExists(SourcePath + "hasil\Simak\_internal\openvino")
  #define AdaOV
  #define KompUtama "; Components: utama"
#else
  #define KompUtama ""
#endif

; Pemasang uji (ISCC /DUJI) memakai identitas dan folder sendiri supaya uji pemasangan tidak menyentuh Simak yang sudah terpasang.
#ifdef UJI
  #define IdAplikasi "{{0A1B2C3D-4E5F-4A6B-8C7D-9E0F1A2B3C4D}"
  #define IdPendaftaran "{0A1B2C3D-4E5F-4A6B-8C7D-9E0F1A2B3C4D}"
  #define NamaAplikasi "Simak uji"
  #define FolderAplikasi "Simak-uji"
  #define AkhiranBerkas "-uji"
#else
  #define IdAplikasi "{{6C5E3B1A-7D2F-4C8A-9E41-5B0A2F7D3C19}"
  #define IdPendaftaran "{6C5E3B1A-7D2F-4C8A-9E41-5B0A2F7D3C19}"
  #define NamaAplikasi "Simak"
  #define FolderAplikasi "Simak"
  #define AkhiranBerkas ""
#endif

[Setup]
AppId={#IdAplikasi}
AppName={#NamaAplikasi}
AppVersion={#Versi}
AppPublisher=YSB.OAA
DefaultDirName={autopf}\{#FolderAplikasi}
DefaultGroupName={#NamaAplikasi}
PrivilegesRequired=lowest
OutputDir=keluar
OutputBaseFilename=Simak-Setup-{#Versi}{#AkhiranBerkas}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\notula\tampilan\simak.ico
UninstallDisplayIcon={app}\Simak.exe
DisableProgramGroupPage=yes
; Memberi tahu Windows bahwa ikon berubah, supaya pintasan dan taskbar memuat ulang ikon Simak yang baru
ChangesAssociations=yes
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
UninstallDisplayName={#NamaAplikasi}
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible

#ifdef AdaOV
[Types]
Name: "standar"; Description: "Standar (lebih ringan)"
Name: "lengkap"; Description: "Lengkap, termasuk mesin cepat untuk laptop dengan GPU Intel"
Name: "kustom"; Description: "Pilih sendiri"; Flags: iscustom

[Components]
Name: "utama"; Description: "Simak"; Types: standar lengkap kustom; Flags: fixed
Name: "openvino"; Description: "Mesin cepat untuk GPU Intel (OpenVINO). Menambah sekitar 260 MB di disk. Modelnya (sekitar 828 MB) baru diunduh nanti dari dalam Simak, hanya bila Anda mau."; Types: lengkap

#endif

[Tasks]
Name: "desktopicon"; Description: "Buat pintasan di Desktop"; GroupDescription: "Pintasan:"

[Files]
; Mesin cepat dipisah dari program utama: tanpa komponen ini Simak tetap jalan dan hanya memakai Standar (CPU).
Source: "hasil\Simak\*"; DestDir: "{app}"; Excludes: "_internal\openvino*"; Flags: recursesubdirs createallsubdirs ignoreversion{#KompUtama}
; Tiap folder _internal\openvino* (paket, pustaka, dan catatan versinya) ditemukan saat kompilasi, jadi tidak bergantung pada nomor versi.
#ifdef AdaOV
#define CariOV
#define HasilOV
#define NamaFolderOV ""
#sub BarisOpenVINO
  #expr NamaFolderOV = FindGetFileName(CariOV)
Source: "hasil\Simak\_internal\{#NamaFolderOV}\*"; DestDir: "{app}\_internal\{#NamaFolderOV}"; Flags: recursesubdirs createallsubdirs ignoreversion; Components: openvino
#endsub
#for {CariOV = HasilOV = FindFirst(SourcePath + "hasil\Simak\_internal\openvino*", faDirectory); HasilOV; HasilOV = FindNext(CariOV)} BarisOpenVINO
#if CariOV
  #expr FindClose(CariOV)
#endif
#endif

[Icons]
Name: "{autoprograms}\Simak"; Filename: "{app}\Simak.exe"; AppUserModelID: "{#Aumid}"
Name: "{autodesktop}\Simak"; Filename: "{app}\Simak.exe"; Tasks: desktopicon; AppUserModelID: "{#Aumid}"

[Registry]
; Nama tampilan notifikasi Simak. Aplikasi menambahkan ikonnya sendiri saat dibuka. Dihapus bersih saat Simak dihapus.
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\{#Aumid}"; ValueType: string; ValueName: "DisplayName"; ValueData: "Simak"; Flags: uninsdeletekey

[Run]
Filename: "{app}\Simak.exe"; Description: "Buka Simak"; Flags: nowait postinstall skipifsilent

[Messages]
UninstallStatusLabel=Simak dihapus. Rekaman, transkrip, dan model di %LOCALAPPDATA%\Simak tetap ada.

[Code]
const
  KunciUninstall = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#IdPendaftaran}_is1';

var
  VersiLama, PerintahHapus: String;
  HalamanPilihan: TInputOptionWizardPage;

function InitializeSetup(): Boolean;
begin
  Result := True;
  VersiLama := '';
  PerintahHapus := '';
  if RegQueryStringValue(HKCU, KunciUninstall, 'DisplayVersion', VersiLama) then
    RegQueryStringValue(HKCU, KunciUninstall, 'UninstallString', PerintahHapus)
  else if FileExists(ExpandConstant('{localappdata}\Programs\{#FolderAplikasi}\unins000.exe')) then
  begin
    { Entri pendaftaran hilang, tetapi program dan uninstallernya masih ada di folder bawaan }
    VersiLama := '(lama)';
    PerintahHapus := ExpandConstant('{localappdata}\Programs\{#FolderAplikasi}\unins000.exe');
  end;
end;

procedure InitializeWizard();
begin
  if (VersiLama <> '') and (not WizardSilent) then
  begin
    HalamanPilihan := CreateInputOptionPage(wpWelcome, 'Simak sudah terpasang',
      'Versi ' + VersiLama + ' ditemukan di laptop ini.',
      'Pilih yang ingin Anda lakukan. Rekaman, transkrip, dan model Anda tidak berubah.', True, False);
    HalamanPilihan.Add('Perbarui ke versi {#Versi}');
    HalamanPilihan.Add('Hapus Simak saja');
    HalamanPilihan.Values[0] := True;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Kode: Integer;
begin
  Result := True;
  if (HalamanPilihan <> nil) and (CurPageID = HalamanPilihan.ID) and HalamanPilihan.Values[1] then
  begin
    if PerintahHapus <> '' then
      Exec(RemoveQuotes(PerintahHapus), '', '', SW_SHOW, ewWaitUntilTerminated, Kode);
    Result := False;
    Abort;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usDone then
    MsgBox('Simak sudah dihapus. Rekaman, transkrip, dan model suara tetap ada di folder:' + #13#10 + ExpandConstant('{localappdata}\Simak') + #13#10 + 'Hapus folder itu sendiri bila ingin membersihkannya.', mbInformation, MB_OK);
end;
