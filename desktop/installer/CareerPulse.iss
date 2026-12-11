; Per-user installer for the CareerPulse desktop app. No admin rights needed.
; Built by .github/workflows/desktop-build.yml with:  ISCC /DAppVersion=1.0.0 CareerPulse.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6F1C3A52-8B7E-4D2A-9C61-2E5B7A0D4C19}
AppName=CareerPulse
AppVersion={#AppVersion}
AppVerName=CareerPulse {#AppVersion}
AppPublisher=CareerPulse
DefaultDirName={localappdata}\Programs\CareerPulse
DefaultGroupName=CareerPulse
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=
OutputDir=..\dist-installer
OutputBaseFilename=CareerPulse-Setup-{#AppVersion}
SetupIconFile=careerpulse.ico
UninstallDisplayIcon={app}\CareerPulse.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\CareerPulse\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\CareerPulse"; Filename: "{app}\CareerPulse.exe"
Name: "{userdesktop}\CareerPulse"; Filename: "{app}\CareerPulse.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CareerPulse.exe"; Description: "Open CareerPulse now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
