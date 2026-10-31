#define AppName "Repic Vision"
#define AppVersion "0.9.1"
#define AppExeName "RepicVision.exe"
#define AppIcon "assets\RepicVision.ico"

[Setup]
AppId={{F7C4D3B7-8B34-4A27-9D73-6F8726F7C902}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion} Preview
DefaultDirName={localappdata}\Programs\RepicVision
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=installer-output
OutputBaseFilename=RepicVision-Setup-{#AppVersion}-Preview
SetupIconFile={#AppIcon}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
UninstallDisplayIcon={app}\assets\RepicVision.ico
LicenseFile=licenses\NAFNet-MIT.txt

[Files]
Source: "dist\RepicVision\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: checkedonce

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\assets\RepicVision.ico"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\assets\RepicVision.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch Repic Vision"; Flags: nowait postinstall skipifsilent

; Never delete user photos, outputs or model files on uninstall.
