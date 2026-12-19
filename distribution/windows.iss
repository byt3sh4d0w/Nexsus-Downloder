#ifndef AppVersion
  #error AppVersion is required
#endif

[Setup]
AppId={{AA3BD3A5-EDB7-4501-9DFC-C06F7DBE0631}
AppName=Nexus Downloader
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Nexus Downloader
DefaultGroupName=Nexus Downloader
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=Nexus-Downloader-v{#AppVersion}-Windows-x64-Setup
SetupIconFile=..\assets\nexus.ico
UninstallDisplayIcon={app}\Nexus Downloader.exe
CloseApplications=yes
RestartApplications=no
Compression=lzma2
SolidCompression=yes

[Files]
Source: "..\dist\Nexus Downloader\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Icons]
Name: "{group}\Nexus Downloader"; Filename: "{app}\Nexus Downloader.exe"
Name: "{autodesktop}\Nexus Downloader"; Filename: "{app}\Nexus Downloader.exe"; Tasks: desktopicon
