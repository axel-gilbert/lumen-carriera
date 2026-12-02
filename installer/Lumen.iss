; Lumen installer, built by build.ps1 (Inno Setup 6)
#ifndef BuildDir
  #define BuildDir "..\build\dist\Lumen"
#endif
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

[Setup]
AppId={{6F1C2B7E-5A4D-4C3B-9E2A-7D1F0B8C4A21}
AppName=Lumen
AppVersion={#AppVersion}
AppPublisher=Lumen
DefaultDirName={localappdata}\Programs\Lumen
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Lumen-Setup
SetupIconFile=..\app\assets\icon.ico
UninstallDisplayIcon={app}\Lumen.exe
Compression=lzma2/ultra
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: checkedonce
Name: "autostart"; Description: "Start Lumen with Windows (needed to turn the strip off when the PC shuts down)"; Flags: checkedonce

[Files]
Source: "{#BuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Lumen"; Filename: "{app}\Lumen.exe"
Name: "{userdesktop}\Lumen"; Filename: "{app}\Lumen.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Lumen"; ValueData: """{app}\Lumen.exe"" --tray"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
; lets Lumen see other PCs running Lumen on the local network (asks for admin confirmation)
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Lumen peers"" dir=in action=allow protocol=UDP localport=48653 profile=any program=""{app}\Lumen.exe"""; Flags: shellexec runhidden waituntilterminated; Verb: runas; StatusMsg: "Allowing local network access..."; Check: not FirewallRuleExists
Filename: "{app}\Lumen.exe"; Description: "Launch Lumen"; Flags: nowait postinstall skipifsilent
; after an automatic update (silent install with /UPDATE=1), start Lumen again next to the clock
Filename: "{app}\Lumen.exe"; Parameters: "--tray"; Flags: nowait runasoriginaluser; Check: IsUpdate

[Code]
procedure KillLumen();
var R: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Lumen.exe', '', SW_HIDE, ewWaitUntilTerminated, R);
end;

function FirewallRuleExists(): Boolean;
var R: Integer;
begin
  Exec(ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall show rule name="Lumen peers"', '', SW_HIDE, ewWaitUntilTerminated, R);
  Result := (R = 0);
end;

function IsUpdate(): Boolean;
begin
  Result := ExpandConstant('{param:UPDATE|0}') = '1';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then KillLumen();
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then begin
    KillLumen();
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Lumen');
  end;
end;
