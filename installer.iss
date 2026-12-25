#define AppVersion "2.3.0"

[Setup]
AppId={{B4C4DB35-342A-46D0-B77E-6C5DFF5813EC}
AppName=Little Comet
AppVersion={#AppVersion}
AppPublisher=Little Comet
DefaultDirName={localappdata}\Programs\LittleComet
DefaultGroupName=Little Comet
OutputDir=release
OutputBaseFilename=LittleComet-{#AppVersion}-Setup-x64
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
AppMutex=Local\LittleComet_V1
UninstallDisplayName=Little Comet

[Files]
Source: "build\dist\LittleComet\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\Little Comet"; Filename: "{app}\LittleComet.exe"

[Run]
Filename: "{app}\LittleComet.exe"; Description: "启动小彗星"; Flags: nowait postinstall skipifsilent
