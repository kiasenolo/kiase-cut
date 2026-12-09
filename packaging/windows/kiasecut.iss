; Inno Setup script for KiaseCut. Built by build_installer.bat (which passes /DAppVersion=...);
; it packs app-build-exec\kiasecut (build_exec.bat --bundle-mlt) into out\KiaseCut-Setup-<version>.exe
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define Root "..\.."

[Setup]
AppId={{6F0B7A52-3C1E-4D58-9B6A-4B1E2C7D9A31}
AppName=KiaseCut
AppVersion={#AppVersion}
AppPublisher=KIASENOLO
AppPublisherURL=https://github.com/kiasenolo/kiase-cut
DefaultDirName={autopf}\KiaseCut
DefaultGroupName=KiaseCut
; no admin needed: installs to %LOCALAPPDATA%\Programs unless the user picks "all users" in the dialog
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile={#Root}\LICENSE
SetupIconFile={#Root}\.cache\app-icon.ico
UninstallDisplayIcon={app}\kiasecut.exe
OutputDir={#Root}\out
OutputBaseFilename=KiaseCut-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "chinesetraditional"; MessagesFile: "compiler:Languages\ChineseTraditional.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Root}\app-build-exec\kiasecut\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Root}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Root}\THIRD-PARTY-NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Root}\LICENSES\*"; DestDir: "{app}\LICENSES"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\KiaseCut"; Filename: "{app}\kiasecut.exe"
Name: "{autodesktop}\KiaseCut"; Filename: "{app}\kiasecut.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\kiasecut.exe"; Description: "{cm:LaunchProgram,KiaseCut}"; Flags: nowait postinstall skipifsilent
