; The Den - Windows setup wizard (Inno Setup 6). Builds dist\Setup-The-Den-<version>.exe.
;
; The wizard asks where to install, which parts to install, and for the person's sign-in name, password and
; the licence key the owner gave them. It then downloads the LATEST The Den from GitHub and installs it
; (bootstrap.ps1 -> installer\windows\install.ps1). Nothing needs administrator rights.
;
; Build:  iscc /DAppVersion=2.1.0 installer\wizard\windows\TheDen.iss     (see .github\workflows\build-installers.yml)

#ifndef AppVersion
  #define AppVersion "2.1.0"
#endif

[Setup]
AppId={{8E6F3B1A-4C52-4D7B-9A1E-5D0B7C3F2A64}
AppName=The Den
AppVersion={#AppVersion}
AppPublisher=The Den
AppPublisherURL=https://github.com/Tusshar420/The-Den
DefaultDirName={localappdata}\TheDen
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\..\dist
OutputBaseFilename=Setup-The-Den-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=no
UninstallDisplayName=The Den
UsePreviousAppDir=yes
CloseApplications=no
AppendDefaultDirName=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Types]
Name: "full"; Description: "Recommended: everything The Den needs"
Name: "compact"; Description: "Minimal: just The Den"
Name: "custom"; Description: "Custom: I will choose"; Flags: iscustom

[Components]
Name: "core"; Description: "The Den (latest version from GitHub, with its Python packages)"; Types: full compact custom; Flags: fixed
Name: "claude"; Description: "Claude Code and Git (the AI engine that does the work; installed only if missing)"; Types: full
Name: "autostart"; Description: "Start The Den by itself when I sign in to Windows"; Types: full
Name: "network"; Description: "Let other computers on my network connect (only needed for sharing)"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\..\bootstrap\bootstrap.ps1"; DestDir: "{app}\setup-tools"; Flags: ignoreversion
Source: "..\..\windows\uninstall.ps1"; DestDir: "{app}\setup-tools"; Flags: ignoreversion

[UninstallDelete]
Type: dirifempty; Name: "{app}\setup-tools"
Type: dirifempty; Name: "{app}"

[Run]
Filename: "http://127.0.0.1:{code:PortText}/dashboard"; Description: "Open The Den now"; Flags: postinstall shellexec skipifsilent nowait; Check: InstallSucceeded

[Code]
var
  AccountPage: TInputQueryWizardPage;
  KeyPage: TInputQueryWizardPage;
  InstallOk: Boolean;

function SetEnvironmentVariableW(lpName, lpValue: String): Integer;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall';

function PortText(Param: String): String;
begin
  Result := '8787';
end;

function InstallSucceeded: Boolean;
begin
  Result := InstallOk;
end;

function Squash(const S: String): String;
begin
  Result := S;
  StringChange(Result, ' ', '');
  StringChange(Result, #9, '');
  StringChange(Result, #13, '');
  StringChange(Result, #10, '');
end;

function IsUpdate: Boolean;
begin
  Result := FileExists(WizardDirValue + '\app\queue.db');
end;

procedure InitializeWizard;
begin
  AccountPage := CreateInputQueryPage(wpSelectTasks, 'Your account',
    'Choose how you will sign in to The Den.',
    'Pick any name and a password of 8 or more characters. They stay on this computer.');
  AccountPage.Add('Your name for signing in:', False);
  AccountPage.Add('Password:', True);
  AccountPage.Add('Password again:', True);

  KeyPage := CreateInputQueryPage(AccountPage.ID, 'Your licence',
    'Enter the licence key you were given.',
    'Copy the whole key (it starts with DEN1.) and paste it here. The Den checks it with the owner''s Den.');
  KeyPage.Add('Licence key:', False);
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if ((PageID = AccountPage.ID) or (PageID = KeyPage.ID)) and IsUpdate then Result := True;   // an update keeps the login and licence
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Key: String;
begin
  Result := True;
  if CurPageID = AccountPage.ID then
  begin
    if Trim(AccountPage.Values[0]) = '' then
    begin
      MsgBox('Please choose a name to sign in with.', mbError, MB_OK);
      Result := False;
    end
    else if Length(AccountPage.Values[1]) < 8 then
    begin
      MsgBox('Please choose a password of 8 or more characters.', mbError, MB_OK);
      Result := False;
    end
    else if AccountPage.Values[1] <> AccountPage.Values[2] then
    begin
      MsgBox('The two passwords are not the same. Please type them again.', mbError, MB_OK);
      Result := False;
    end;
  end
  else if CurPageID = KeyPage.ID then
  begin
    Key := Squash(KeyPage.Values[0]);
    if (Copy(Key, 1, 5) <> 'DEN1.') or (Length(Key) < 40) then
    begin
      MsgBox('That licence key does not look right. It should start with DEN1. - please copy the whole key again.', mbError, MB_OK);
      Result := False;
    end;
  end;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + NewLine + MemoComponentsInfo + NewLine + NewLine + MemoTasksInfo;
  if not IsUpdate then
    Result := Result + NewLine + NewLine + 'Sign-in name:' + NewLine + Space + Trim(AccountPage.Values[0]);
  if not IsUpdate then
    Result := Result + NewLine + NewLine + 'Licence key:' + NewLine + Space + Copy(Squash(KeyPage.Values[0]), 1, 12) + '...';
  Result := Result + NewLine + NewLine + 'The latest The Den is downloaded from GitHub during setup, so you need an internet connection.';
end;

procedure SetEnv(Name, Value: String);
begin
  SetEnvironmentVariableW(Name, Value);
end;

procedure RunBootstrap;
var
  StatusFile, DoneFile, Params, Line, LastStep, ErrorText, LicenseText: String;
  Lines: TArrayOfString;
  ResultCode, I, N, Waited: Integer;
begin
  StatusFile := ExpandConstant('{tmp}\den-status.txt');
  DoneFile := ExpandConstant('{tmp}\den-exit.txt');
  DeleteFile(StatusFile);
  DeleteFile(DoneFile);

  SetEnv('DEN_STATUS_FILE', StatusFile);
  SetEnv('DEN_INSTALL_YES', '1');
  if not IsUpdate then
  begin
    SetEnv('DEN_LICENSE_KEY', Squash(KeyPage.Values[0]));
    SetEnv('DEN_LOGIN_USER', Trim(AccountPage.Values[0]));
    SetEnv('DEN_LOGIN_PASSWORD', AccountPage.Values[1]);
  end;
  if not WizardIsComponentSelected('claude') then SetEnv('DEN_SKIP_CLAUDE', '1');
  if not WizardIsComponentSelected('autostart') then SetEnv('DEN_NO_AUTOSTART', '1');
  if WizardIsComponentSelected('network') then SetEnv('DEN_NETWORK', '1');
  if not WizardIsTaskSelected('desktopicon') then SetEnv('DEN_NO_DESKTOP_ICON', '1');

  Params := '/C powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{app}\setup-tools\bootstrap.ps1') + '" -InstallDir "' + ExpandConstant('{app}\app') + '"' +
    ' && echo OK>"' + DoneFile + '" || echo FAIL>"' + DoneFile + '"';

  WizardForm.StatusLabel.Caption := 'Starting...';
  WizardForm.FilenameLabel.Caption := 'This takes about 5 to 10 minutes. Please keep this window open.';
  WizardForm.ProgressGauge.Min := 0;
  WizardForm.ProgressGauge.Max := 100;
  WizardForm.ProgressGauge.Position := 2;

  if not Exec(ExpandConstant('{sys}\cmd.exe'), Params, '', SW_HIDE, ewNoWait, ResultCode) then
  begin
    MsgBox('Setup could not start its installer script (code ' + IntToStr(ResultCode) + ').', mbError, MB_OK);
    SetEnv('DEN_LOGIN_PASSWORD', '');
    SetEnv('DEN_LICENSE_KEY', '');
    Exit;
  end;

  Waited := 0;
  while (not FileExists(DoneFile)) and (Waited < 3600000) do
  begin
    Sleep(400);
    Waited := Waited + 400;
    Application.ProcessMessages;
    if LoadStringsFromFile(StatusFile, Lines) then
    begin
      N := GetArrayLength(Lines);
      for I := N - 1 downto 0 do
        if Copy(Lines[I], 1, 5) = 'STEP ' then
        begin
          if Lines[I] <> LastStep then
          begin
            LastStep := Lines[I];
            WizardForm.StatusLabel.Caption := 'Step ' + Copy(Lines[I], 6, 200);
            WizardForm.ProgressGauge.Position := 5 + (StrToIntDef(Copy(Lines[I], 6, 1), 0) * 90) div 7;
          end;
          Break;
        end;
    end;
  end;
  WizardForm.ProgressGauge.Position := 100;

  SetEnv('DEN_LOGIN_PASSWORD', '');
  SetEnv('DEN_LICENSE_KEY', '');

  ErrorText := '';
  LicenseText := '';
  if LoadStringsFromFile(StatusFile, Lines) then
    for I := 0 to GetArrayLength(Lines) - 1 do
    begin
      Line := Trim(Lines[I]);
      if Copy(Line, 1, 6) = 'ERROR:' then ErrorText := Trim(Copy(Line, 7, 500));
      if Copy(Line, 1, 15) = 'LICENSE: problem' then LicenseText := Trim(Copy(Line, 17, 500));
      if Line = 'DONE' then InstallOk := True;
    end;

  if ErrorText <> '' then
  begin
    InstallOk := False;
    MsgBox('The Den could not be installed.' + #13#10#13#10 + ErrorText + #13#10#13#10 +
      'Nothing is broken: you can run this setup again. A log is in ' + ExpandConstant('{localappdata}\TheDen\logs\install.log'), mbError, MB_OK);
  end
  else if not InstallOk then
    MsgBox('Setup did not finish. Please run it again. A log is in ' + ExpandConstant('{localappdata}\TheDen\logs\install.log'), mbError, MB_OK)
  else if LicenseText <> '' then
    MsgBox('The Den is installed, but your licence is not active yet:' + #13#10#13#10 + LicenseText + #13#10#13#10 +
      'The Den must reach the owner''s computer once to check the licence. Connect to the same network (or VPN) as the owner, then open The Den: it checks again by itself.', mbInformation, MB_OK);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then RunBootstrap;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    if MsgBox('Also delete your own data (tasks, projects, notes and logins)?' + #13#10#13#10 +
        'Choose No to keep it, for example to install The Den again later.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      SetEnv('DEN_DELETE_DATA', '1');
    SetEnv('DEN_INSTALL_YES', '1');
    Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\setup-tools\uninstall.ps1') + '" -InstallDir "' + ExpandConstant('{app}\app') + '"',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
end;
