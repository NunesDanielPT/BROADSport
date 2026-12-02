; Instalador Windows (Inno Setup 6). O GitHub Actions passa /DAppVersion=x.y.z
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{6E2B1C4F-8D7A-4B3E-9C51-B40AD5B0A701}
AppName=BROADSport
AppVersion={#AppVersion}
AppPublisher=Daniel Nunes
AppPublisherURL=https://github.com/NunesDanielPT/BROADSport
DefaultDirName={autopf}\BROADSport
DefaultGroupName=BROADSport
OutputDir=..\dist
OutputBaseFilename=BROADSport-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
ShowLanguageDialog=yes
UninstallDisplayIcon={app}\BROADSport.exe
SetupIconFile=icon.ico
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\BROADSport\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BROADSport"; Filename: "{app}\BROADSport.exe"
Name: "{autodesktop}\BROADSport"; Filename: "{app}\BROADSport.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BROADSport.exe"; Description: "{cm:LaunchProgram,BROADSport}"; Flags: nowait postinstall skipifsilent
; atualização feita pela própria app (/UPDATE=1): reabrir o programa no fim
Filename: "{app}\BROADSport.exe"; Flags: nowait; Check: IsAppUpdate

[Code]
function IsAppUpdate: Boolean;
begin
  Result := ExpandConstant('{param:UPDATE|0}') = '1';
end;
