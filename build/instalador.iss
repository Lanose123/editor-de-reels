; Instalador Windows (Inno Setup) para o Editor de Reels
; Compile com: iscc build\instalador.iss

#define AppName "Editor de Reels"
#define AppVersion "1.0.0"
#define AppExeName "EditorReels.exe"

[Setup]
AppId={{7E8B52E4-4F92-4C6B-9E8F-3D1A0E4C8A12}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\EditorReels
DefaultGroupName={#AppName}
OutputDir=dist
OutputBaseFilename=EditorReels-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Area de Trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "dist\EditorReels\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Registry]
; Associar extensao .reelsproj ao EditorReels.exe
Root: HKA; Subkey: "Software\Classes\.reelsproj"; ValueType: string; ValueName: ""; ValueData: "EditorReels.Projeto"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\EditorReels.Projeto"; ValueType: string; ValueName: ""; ValueData: "Projeto do Editor de Reels"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\EditorReels.Projeto\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExeName},0"
Root: HKA; Subkey: "Software\Classes\EditorReels.Projeto\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExeName}"" ""%1"""

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Abrir {#AppName}"; Flags: nowait postinstall skipifsilent
