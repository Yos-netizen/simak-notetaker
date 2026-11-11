; Pemasang Simak. Dibangun lewat pemasang\bangun.ps1. Tanpa tanda tangan digital, jadi Windows menampilkan SmartScreen.
; Dipasang per pengguna (tanpa administrator). Data rapat ada di %LOCALAPPDATA%\Simak dan TIDAK dihapus oleh uninstaller.

#define Versi "0.9.0"

[Setup]
AppId={{6C5E3B1A-7D2F-4C8A-9E41-5B0A2F7D3C19}
AppName=Simak
AppVersion={#Versi}
AppPublisher=YSB.OAA
DefaultDirName={autopf}\Simak
DefaultGroupName=Simak
PrivilegesRequired=lowest
OutputDir=keluar
OutputBaseFilename=Simak-Setup-{#Versi}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\notula\tampilan\simak.ico
UninstallDisplayIcon={app}\Simak.exe
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
UninstallDisplayName=Simak
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Buat pintasan di Desktop"; GroupDescription: "Pintasan:"

[Files]
Source: "hasil\Simak\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Simak"; Filename: "{app}\Simak.exe"
Name: "{autodesktop}\Simak"; Filename: "{app}\Simak.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Simak.exe"; Description: "Buka Simak"; Flags: nowait postinstall skipifsilent

[Messages]
UninstallStatusLabel=Simak dihapus. Rekaman, transkrip, dan model di %LOCALAPPDATA%\Simak tetap ada.

[Code]
const
  KunciUninstall = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6C5E3B1A-7D2F-4C8A-9E41-5B0A2F7D3C19}_is1';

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
  else if FileExists(ExpandConstant('{localappdata}\Programs\Simak\unins000.exe')) then
  begin
    { Entri pendaftaran hilang, tetapi program dan uninstallernya masih ada di folder bawaan }
    VersiLama := '(lama)';
    PerintahHapus := ExpandConstant('{localappdata}\Programs\Simak\unins000.exe');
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
