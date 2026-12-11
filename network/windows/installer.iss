; ClearTube Windows installer (Inno Setup 6). Per-user install, no admin needed.
; Build ClearTube.exe first (build.ps1), then:  ISCC network\windows\installer.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6F1C2B7A-3D4E-4C8B-9A61-C1EA27B0E5D3}
AppName=ClearTube
AppVersion={#AppVersion}
AppPublisher=Aaryan Bindage
AppPublisherURL=https://github.com/aaryanbindage/ClearTube
DefaultDirName={localappdata}\Programs\ClearTube
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=ClearTube-Setup
SetupIconFile=ClearTube.ico
UninstallDisplayIcon={app}\ClearTube.exe
UninstallDisplayName=ClearTube
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: autostart; Description: "Start ClearTube automatically when I sign in (recommended)"

[Files]
Source: "..\..\dist\ClearTube.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\ClearTube"; Filename: "{app}\ClearTube.exe"; Parameters: "run"
Name: "{userprograms}\ClearTube Dashboard"; Filename: "http://127.0.0.1:8971/"

[Run]
; "install" registers autostart and starts ClearTube in the background.
Filename: "{app}\ClearTube.exe"; Parameters: "install"; Tasks: autostart; Flags: runhidden
Filename: "{app}\ClearTube.exe"; Parameters: "run"; Tasks: not autostart; \
  Description: "Start ClearTube now"; Flags: postinstall nowait skipifsilent

[UninstallRun]
; Stops ClearTube, restores the proxy setting, removes autostart and the certificate.
Filename: "{app}\ClearTube.exe"; Parameters: "uninstall"; Flags: runhidden; RunOnceId: "ClearTubeUninstall"
