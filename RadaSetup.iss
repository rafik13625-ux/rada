#define AppVersion "0.0.3"
[Setup]
AppName=РАДА
AppVersion={#AppVersion}
AppPublisher=Rada
DefaultDirName={localappdata}\Programs\Rada
DefaultGroupName=РАДА
DisableDirPage=no
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayName=РАДА — голосовой ассистент
OutputDir=installer
OutputBaseFilename=RadaSetup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; Flags: unchecked

[Files]
Source: "dist\Rada\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\РАДА"; Filename: "{app}\Rada.exe"
Name: "{group}\Удалить РАДУ"; Filename: "{uninstallexe}"
Name: "{autodesktop}\РАДА"; Filename: "{app}\Rada.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Rada.exe"; Description: "Запустить РАДУ"; Flags: nowait postinstall skipifsilent

