[Setup]
AppId=NexoraAI.Desktop
AppName=Nexora AI
AppVersion=0.2.0
DefaultDirName={localappdata}\Programs\NexoraAI
DefaultGroupName=Nexora AI
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=yes
UninstallDisplayIcon={app}\Nexora.exe
Compression=lzma2/fast
SolidCompression=yes
OutputDir=..\build\release
OutputBaseFilename=Nexora-Setup
WizardStyle=modern
CloseApplications=yes

[Files]
Source: "..\build\windows\*"; DestDir: "{app}"; Excludes: "private\*,*.db,*.db-*,.env,__pycache__\*"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\Nexora AI"; Filename: "{app}\Nexora.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Nexora AI"; Filename: "{app}\Nexora.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\Nexora.exe"; Description: "Open Nexora AI"; Flags: nowait postinstall skipifsilent
