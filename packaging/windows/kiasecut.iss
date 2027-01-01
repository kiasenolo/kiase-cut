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
; (stopped halfway, the old files are gone and the new ones not there)
AllowCancelDuringInstall=no

; (Windows' display language picks one; zh-HK/MO fall to 繁體中文, the first Chinese one listed. The language files are Inno
; Setup's own translations, kept here because its installed copy has British English and older ones the Chinese only unofficially.)
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "englishbritish"; MessagesFile: "languages\EnglishBritish.isl"
Name: "chinesetraditional"; MessagesFile: "languages\ChineseTraditional.isl"
Name: "chinesesimplified"; MessagesFile: "languages\ChineseSimplified.isl"

[CustomMessages]
english.DeleteSettings=Also delete KiaseCut's settings (projects folder, panel layouts, recent projects, shortcuts)?%n%nYour projects and Library in Documents\KiaseCut are kept either way.
englishbritish.DeleteSettings=Also delete KiaseCut's settings (projects folder, panel layouts, recent projects, shortcuts)?%n%nYour projects and Library in Documents\KiaseCut are kept either way.
chinesetraditional.DeleteSettings=要一起刪掉 KiaseCut 的設定嗎？（專案資料夾、面板佈局、最近的專案、快速鍵）%n%n文件\KiaseCut 裡的專案和 Library 不管選哪個都會留著。
chinesesimplified.DeleteSettings=要一起删除 KiaseCut 的设置吗？（项目文件夹、面板布局、最近的项目、快捷键）%n%n文档\KiaseCut 里的项目和 Library 无论选哪个都会保留。

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

; What an older version put there and this one does not have: MLT loads every plug-in it finds in its folder, and those of 0.5.0b1 and
; before (all of Kdenlive) do not fit another Qt - "entry point not found" each time the engine started. Only folders this installer alone
; fills, each told by a file of its own. Not all of _internal: the user may have put a whisper-cli of their own in its tools folder.
[InstallDelete]
Type: filesandordirs; Name: "{app}\mlt"; Check: HasFile('mlt\bin\libmlt-7.dll')
Type: filesandordirs; Name: "{app}\engine"; Check: HasFile('engine\kiasecut-engine.exe')
Type: filesandordirs; Name: "{app}\_internal\PySide6"; Check: HasFile('_internal\PySide6\Qt6Core.dll')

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

[Code]
function HasFile(Name: String): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\') + Name);
end;

// The settings (QSettings) live in the registry, not in the program's folder: uninstalling leaves them, and a later
// install starts with the old projects folder and the old panel layouts. Ask whether to delete them too
// (never in a silent uninstall; Documents\KiaseCut, with the user's projects and Library, is never touched).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
    if MsgBox(CustomMessage('DeleteSettings'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    begin
      RegDeleteKeyIncludingSubkeys(HKCU, 'Software\KiaseCut');
      RegDeleteKeyIncludingSubkeys(HKCU, 'Software\tesetoa');
    end;
end;
