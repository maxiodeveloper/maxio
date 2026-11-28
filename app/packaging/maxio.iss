; Inno Setup script for maxio-setup-<version>.exe
;   ISCC /DAppVersion=0.8.0 packaging\maxio.iss      (build.ps1 does this after PyInstaller)
; Installs for the current user only (no administrator prompt). AI engines, models and the
; user's data live in %LOCALAPPDATA%\maxio and are neither installed nor removed here.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{B6C1E0B4-6F0E-4D55-9B7B-6D1A4E7F2A10}
AppName=maxio
AppVersion={#AppVersion}
AppVerName=maxio {#AppVersion}
AppPublisher=maxio
AppPublisherURL=https://github.com/maxiodeveloper/maxio
DefaultDirName={localappdata}\Programs\maxio
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=maxio-setup-{#AppVersion}
SetupIconFile=..\maxio\assets\maxio.ico
UninstallDisplayIcon={app}\maxio.exe
UninstallDisplayName=maxio
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; An update is installed while maxio may still be closing: wait for it, then replace its files.
CloseApplications=force
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "autostart"; Description: "Start maxio when Windows starts (it waits in the corner of the screen)"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "maxio"; ValueData: """{app}\maxio.exe"""; Tasks: autostart; Flags: uninsdeletevalue

[InstallDelete]
; Files of an older version must not linger next to the new ones.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\maxio\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\maxio"; Filename: "{app}\maxio.exe"
Name: "{autodesktop}\maxio"; Filename: "{app}\maxio.exe"; Tasks: desktopicon

[Run]
; Also runs after a silent update, so maxio reopens in the new version.
Filename: "{app}\maxio.exe"; Description: "Open maxio"; Flags: nowait postinstall

[UninstallRun]
; The 06:30 morning-brief task (if the user switched it on) would point at a removed program.
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /F /TN ""maxio morning brief"""; Flags: runhidden; RunOnceId: "RemoveBriefTask"
