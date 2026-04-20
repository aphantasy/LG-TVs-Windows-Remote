; Inno Setup script for LG Control (Windows 11, per-user).
; Compile with: ISCC installer/LG-Control.iss
; or via build.py which passes /DMyAppVersion=x.y.z

#ifndef MyAppVersion
#define MyAppVersion "2.0.0"
#endif
#define MyAppName      "LG Control"
#define MyAppExeName   "LG-Control.exe"
#define MyAppPublisher "Dov Zelinger"
#define MyAppURL       "https://github.com/"

[Setup]
AppId={{B2F4C5E4-4FE2-4A3C-9B7F-3F52A2E0C9A1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
VersionInfoVersion={#MyAppVersion}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=Output
OutputBaseFilename=LG-Control-Setup-{#MyAppVersion}
SetupIconFile=..\assets\bear.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64
MinVersion=10.0.19041
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startmenuicon"; Description: "Create a Start Menu shortcut"; GroupDescription: "Shortcuts:"; Flags: checkedonce

[Files]
; Ship the whole PyInstaller one-folder output.
Source: "..\dist\LG-Control\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userstartmenu}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: startmenuicon
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
; Allow SSDP (UDP 1900) + WoL replies (UDP 9) through Windows Firewall.
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""LG Control SSDP"" dir=in action=allow protocol=UDP localport=1900 program=""{app}\{#MyAppExeName}"""; Flags: runhidden
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""LG Control WoL"" dir=out action=allow protocol=UDP remoteport=9 program=""{app}\{#MyAppExeName}"""; Flags: runhidden
; Launch the app at the end of setup.
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""LG Control SSDP"""; Flags: runhidden
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""LG Control WoL"""; Flags: runhidden

[UninstallDelete]
; Leave the per-user config in place; remove app files only.
Type: filesandordirs; Name: "{app}"
