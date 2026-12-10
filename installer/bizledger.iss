; BizLedger Windows Installer (Inno Setup 6)
; Produces a self-contained setup wizard: BizLedger-Setup-<version>.exe

#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

#ifndef OutputDirPath
  #define OutputDirPath "..\release"
#endif

#ifndef OutputBaseName
  #define OutputBaseName "BizLedger-Setup-" + AppVersion
#endif

[Setup]
AppId={{B48C17C2-8B1E-4D9F-A7D2-9F5E38B10C41}
AppName=BizLedger
AppVersion={#AppVersion}
AppVerName=BizLedger {#AppVersion}
AppPublisher=BizLedger
AppPublisherURL=https://github.com/Nkurunziza-janvier/BizLedger
AppSupportURL=https://github.com/Nkurunziza-janvier/BizLedger/issues
DefaultDirName={autopf}\BizLedger
DefaultGroupName=BizLedger
AllowNoIcons=yes
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir={#OutputDirPath}
OutputBaseFilename={#OutputBaseName}
SetupIconFile=..\app\resources\bizledger.ico
UninstallDisplayIcon={app}\BizLedger.exe
UninstallDisplayName=BizLedger
WizardStyle=modern
WizardImageFile=assets\wizard_sidebar.bmp
WizardSmallImageFile=assets\wizard_small.bmp
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
CloseApplications=yes
RestartApplications=yes
VersionInfoVersion=1.1.0.0
VersionInfoCompany=BizLedger
VersionInfoDescription=BizLedger Installer

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
WelcomeLabel2=This wizard will install [name/ver] on your computer.%n%nBizLedger runs completely offline and keeps your business records safely in your local user data folder (%LOCALAPPDATA%\BizLedger), separate from the application files.
FinishedLabel=Setup has finished installing [name] on your computer. Your business records remain stored safely in %LOCALAPPDATA%\BizLedger.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\BizLedger\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\BizLedger"; Filename: "{app}\BizLedger.exe"; IconFilename: "{app}\BizLedger.exe"
Name: "{autodesktop}\BizLedger"; Filename: "{app}\BizLedger.exe"; IconFilename: "{app}\BizLedger.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BizLedger.exe"; Description: "{cm:LaunchProgram,BizLedger}"; Flags: nowait postinstall skipifsilent
