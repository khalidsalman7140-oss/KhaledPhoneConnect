; Inno Setup script - generates KhaledPhoneConnect-Setup.exe
; Requires Inno Setup 6: https://jrsoftware.org/isdl.php

#define MyAppName "Khaled Phone Connect"
#define MyAppVersion "1.0"
#define MyAppPublisher "Khaled Salman"
#define MyAppExeName "KhaledPhoneConnect.exe"

[Setup]
AppId={{B8C1D2E3-4F5A-6B7C-8D9E-0F1A2B3C4D5E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=© 2027 Khaled Salman
DefaultDirName={autopf}\KhaledPhoneConnect
DefaultGroupName=Khaled Phone Connect
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=KhaledPhoneConnect-Setup
SetupIconFile=..\app\assets\icon.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Run Khaled Phone Connect when Windows starts"; GroupDescription: "Startup:"

[Files]
Source: "..\dist\KhaledPhoneConnect.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Khaled Phone Connect"; Filename: "{app}\{#MyAppExeName}"
Name: "{commondesktop}\Khaled Phone Connect"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{commonstartup}\Khaled Phone Connect"; Filename: "{app}\{#MyAppExeName}"; Tasks: startup

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Khaled Phone Connect"; Flags: nowait postinstall skipifsilent
