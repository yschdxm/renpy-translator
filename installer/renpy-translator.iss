; Ren'Py 翻译工具 — Windows 安装包（Inno Setup 6）
; 构建: "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\renpy-translator.iss
; 版本号: CI 用 /DAppVersion=x.y.z 覆盖（取 tag），本地默认 0.2.0

#ifndef AppVersion
#define AppVersion "0.2.0"
#endif

; 布局：
;   {app}\              应用本体（PyInstaller onedir，单用户目录免管理员）
;   {app}\tools\        unrpyc + python-embed（CI staging 下载）
;   {app}\.rt_home      数据目录指针（向导页选择，ssPostInstall 写入）
;   数据目录默认 {localappdata}\renpy-translator，用户可在向导或应用内修改

[Setup]
; 升级沿用单语言版本的默认 AppId，界面名称随语言变化。
AppId=Ren'Py 翻译工具
AppName={cm:Product}
VersionInfoProductName=Ren'Py Translator
VersionInfoDescription=Ren'Py Translator Setup
LanguageDetectionMethod=uilanguage
ShowLanguageDialog=yes
UsePreviousLanguage=yes
AppVersion={#AppVersion}
AppPublisher=yschdxm
; 单用户安装（%LOCALAPPDATA%\Programs，VS Code 同款模型）：免管理员、无 UAC
DefaultDirName={userpf}\renpy-translator
DefaultGroupName={cm:Product}
OutputDir=..\dist\installer
OutputBaseFilename=renpy-translator-setup-{#AppVersion}-windows
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayName={cm:Product}
SetupIconFile=icon.ico
; 原路径升级覆盖旧卸载日志，避免沿用递归删除 {app} 的旧记录。
UninstallLogMode=overwrite

; 首项英文用于系统界面语言未匹配的情况。
[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl,i18n\en.isl"
Name: "zhHans"; MessagesFile: "compiler:Default.isl,i18n\zh-Hans.isl"
Name: "zhHant"; MessagesFile: "compiler:Default.isl,i18n\zh-Hant.isl"
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl,i18n\ar.isl"
Name: "bg"; MessagesFile: "compiler:Languages\Bulgarian.isl,i18n\bg.isl"
Name: "bn"; MessagesFile: "compiler:Default.isl,i18n\bn.isl"
Name: "cs"; MessagesFile: "compiler:Languages\Czech.isl,i18n\cs.isl"
Name: "da"; MessagesFile: "compiler:Languages\Danish.isl,i18n\da.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl,i18n\de.isl"
Name: "el"; MessagesFile: "compiler:Default.isl,i18n\el.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl,i18n\es.isl"
Name: "fa"; MessagesFile: "compiler:Default.isl,i18n\fa.isl"
Name: "fi"; MessagesFile: "compiler:Languages\Finnish.isl,i18n\fi.isl"
Name: "fil"; MessagesFile: "compiler:Default.isl,i18n\fil.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl,i18n\fr.isl"
Name: "he"; MessagesFile: "compiler:Languages\Hebrew.isl,i18n\he.isl"
Name: "hi"; MessagesFile: "compiler:Default.isl,i18n\hi.isl"
Name: "hu"; MessagesFile: "compiler:Languages\Hungarian.isl,i18n\hu.isl"
Name: "id"; MessagesFile: "compiler:Default.isl,i18n\id.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl,i18n\it.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl,i18n\ja.isl"
Name: "km"; MessagesFile: "compiler:Default.isl,i18n\km.isl"
Name: "ko"; MessagesFile: "compiler:Languages\Korean.isl,i18n\ko.isl"
Name: "mr"; MessagesFile: "compiler:Default.isl,i18n\mr.isl"
Name: "ms"; MessagesFile: "compiler:Default.isl,i18n\ms.isl"
Name: "my"; MessagesFile: "compiler:Default.isl,i18n\my.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl,i18n\nl.isl"
Name: "no"; MessagesFile: "compiler:Languages\Norwegian.isl,i18n\no.isl"
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl,i18n\pl.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl,i18n\pt.isl"
Name: "ro"; MessagesFile: "compiler:Default.isl,i18n\ro.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl,i18n\ru.isl"
Name: "sr"; MessagesFile: "compiler:Default.isl,i18n\sr.isl"
Name: "sv"; MessagesFile: "compiler:Languages\Swedish.isl,i18n\sv.isl"
Name: "ta"; MessagesFile: "compiler:Languages\Tamil.isl,i18n\ta.isl"
Name: "te"; MessagesFile: "compiler:Default.isl,i18n\te.isl"
Name: "th"; MessagesFile: "compiler:Languages\Thai.isl,i18n\th.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl,i18n\tr.isl"
Name: "uk"; MessagesFile: "compiler:Languages\Ukrainian.isl,i18n\uk.isl"
Name: "ur"; MessagesFile: "compiler:Default.isl,i18n\ur.isl"
Name: "vi"; MessagesFile: "compiler:Default.isl,i18n\vi.isl"

[LangOptions]
zhHans.LanguageName=简体中文
zhHans.LanguageID=$0804
zhHant.LanguageName=繁體中文
zhHant.LanguageID=$0404
bn.LanguageName=বাংলা
bn.LanguageID=$0445
el.LanguageName=Ελληνικά
el.LanguageID=$0408
fa.LanguageName=فارسی
fa.LanguageID=$0429
fa.RightToLeft=yes
fil.LanguageName=Filipino
fil.LanguageID=$0464
hi.LanguageName=हिन्दी
hi.LanguageID=$0439
id.LanguageName=Bahasa Indonesia
id.LanguageID=$0421
km.LanguageName=ខ្មែរ
km.LanguageID=$0453
mr.LanguageName=मराठी
mr.LanguageID=$044E
ms.LanguageName=Bahasa Melayu
ms.LanguageID=$043E
my.LanguageName=မြန်မာဘာသာ
my.LanguageID=$0455
ro.LanguageName=Română
ro.LanguageID=$0418
sr.LanguageName=Српски
sr.LanguageID=$281A
te.LanguageName=తెలుగు
te.LanguageID=$044A
ur.LanguageName=اردو
ur.LanguageID=$0420
ur.RightToLeft=yes
vi.LanguageName=Tiếng Việt
vi.LanguageID=$042A

[Files]
Source: "..\dist\renpy-translator\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\staging\tools\*"; DestDir: "{app}\tools"; Flags: recursesubdirs ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\{code:ShortcutName}"; Filename: "{app}\renpy-translator.exe"
Name: "{autodesktop}\{code:ShortcutName}"; Filename: "{app}\renpy-translator.exe"

[Run]
Filename: "{app}\renpy-translator.exe"; Description: "{cm:Launch}"; Flags: postinstall nowait skipifsilent unchecked

[Code]
var
  DataDirPage: TInputDirWizardPage;
  UpdateMode: Boolean;   // 原路径更新：跳过目录/数据页，保留现有 .rt_home
  AskedUpdate: Boolean;  // 上一步退回欢迎页再前进时不重问
  InstalledShortcut: String;

const
  // AppId 沿用旧版 AppName，单用户安装的卸载键在 HKCU 下同名
  UninstKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\Ren''Py 翻译工具_is1';

function GetPrevInstall(var Dir, Version: String): Boolean;
begin
  Result := RegQueryStringValue(HKCU, UninstKey, 'InstallLocation', Dir)
    and RegQueryStringValue(HKCU, UninstKey, 'DisplayVersion', Version);
end;

// 升级可能改用另一种语言。覆盖旧快捷方式，避免旧名称残留在桌面。
function ShortcutName(Param: String): String;
var
  PrevDir, PrevVer, Saved: String;
begin
  if InstalledShortcut = '' then
  begin
    InstalledShortcut := CustomMessage('Product');
    if GetPrevInstall(PrevDir, PrevVer) and
       (CompareText(AddBackslash(PrevDir), ExpandConstant('{app}\')) = 0) then
    begin
      // 旧版没有记录快捷方式名称，统一使用中文。
      Saved := GetPreviousData('ShortcutName', 'Ren''Py 翻译工具');
      if (Saved <> '') and (ExtractFileName(Saved) = Saved) and (Pos(':', Saved) = 0) then
        InstalledShortcut := Saved;
    end;
  end;
  Result := InstalledShortcut;
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'ShortcutName', ShortcutName(''));
end;

procedure InitializeWizard();
begin
  DataDirPage := CreateInputDirPage(wpSelectDir,
    CustomMessage('DataTitle'), CustomMessage('DataDesc'),
    CustomMessage('DataHelp'),
    False, '');
  DataDirPage.Add(CustomMessage('DataLabel'));
  DataDirPage.Values[0] := ExpandConstant('{localappdata}\renpy-translator');
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  PrevDir, PrevVer: String;
begin
  Result := True;
  if (CurPageID = wpWelcome) and (not AskedUpdate) then
  begin
    AskedUpdate := True;
    // 检测到已安装版本：让用户选择原路径更新，还是全新安装另选路径
    if GetPrevInstall(PrevDir, PrevVer)
       and FileExists(AddBackslash(PrevDir) + 'renpy-translator.exe') then
    begin
      if MsgBox(FmtMessage(CustomMessage('Update'), [PrevVer, PrevDir]),
                mbConfirmation, MB_YESNO) = IDYES then
      begin
        UpdateMode := True;
        // 跳过的目录页不再显示，显式锁定目标目录
        WizardForm.DirEdit.Text := AddBackslash(PrevDir);
      end;
    end;
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  // 更新模式：目录与数据目录都沿用现状，两页都跳过
  Result := UpdateMode and ((PageID = wpSelectDir) or (PageID = DataDirPage.ID));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Result := '';
  // 关闭正在运行的实例（托盘/界面/后台服务是同一 exe 的多个进程，
  // /IM 全部结束；没有在跑时 taskkill 静默失败，无副作用）。
  // 被结束的正在执行任务会在新版首启时统一标记为 interrupted，可重发续跑
  Exec(ExpandConstant('{cmd}'),
       '/C taskkill /IM renpy-translator.exe /F >NUL 2>&1',
       '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(1000);  // 等文件句柄释放
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  PointerFile: String;
  PointerLines: TArrayOfString;
begin
  if CurStep = ssPostInstall then
  begin
    PointerFile := ExpandConstant('{app}\.rt_home');
    if not UpdateMode and not (WizardSilent and FileExists(PointerFile)) then
    begin
      if not ForceDirectories(DataDirPage.Values[0]) then
        RaiseException(CustomMessage('CreateError') + ' ' + DataDirPage.Values[0]);
      SetArrayLength(PointerLines, 1);
      PointerLines[0] := DataDirPage.Values[0];
      if not SaveStringsToUTF8FileWithoutBOM(PointerFile, PointerLines, False) then
        RaiseException(CustomMessage('PointerError') + ' ' + PointerFile);
    end;
  end;
end;

// 与 rt_home.home 一致，优先使用应用迁移后的平台指针。
// 卸载时不猜测缺失/损坏的路径，也不清理开发环境的 RT_HOME。
function ActivePointer(): String;
begin
  Result := ExpandConstant('{userappdata}\renpy-translator\.rt_home');
  if not FileExists(Result) then Result := ExpandConstant('{app}\.rt_home');
end;

function ReadDataDir(const PointerFile: String): String;
var
  Raw: AnsiString;
  Lines: TStringList;
begin
  Result := '';
  if not LoadStringFromFile(PointerFile, Raw) then Exit;
  if Length(Raw) < 4 then Exit;
  if ((Ord(Raw[1]) = $FF) and (Ord(Raw[2]) = $FE)) or
     ((Ord(Raw[1]) = $FE) and (Ord(Raw[2]) = $FF)) then
  begin
    if Length(Raw) mod 2 <> 0 then Exit;
    Lines := TStringList.Create;
    try
      Lines.LoadFromFile(PointerFile);
      if Lines.Count = 1 then Result := Lines[0];
    finally
      Lines.Free;
    end;
  end
  else
  begin
    Result := UTF8Decode(Raw);
    // 旧版安装器按系统 ANSI 代码页写入。
    if UTF8Encode(Result) <> Raw then Result := String(Raw);
  end;
  if Copy(Result, 1, 1) = #$FEFF then Delete(Result, 1, 1);
  Result := RemoveBackslashUnlessRoot(Trim(Result));
end;

function GetFileAttributesW(Path: String): Cardinal;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function ContainsPath(const Folder, Path: String): Boolean;
begin
  Result := Pos(Uppercase(AddBackslash(Folder)), Uppercase(AddBackslash(Path))) = 1;
end;

function SafeDataDir(const Folder: String): Boolean;
var
  Parent: String;
  Entry: TFindRec;
  I: Integer;
  Ch: String;
begin
  Result := False;
  if (Length(Folder) <= 3) or (Copy(Folder, 2, 2) <> ':\') or
     (Pos(Uppercase(Copy(Folder, 1, 1)), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ') = 0) then Exit;
  // 部分 Inno 版本的 Pos 会将代码页外的字符转换为问号，逐个比较 Unicode 字符。
  for I := 3 to Length(Folder) do
  begin
    Ch := Copy(Folder, I, 1);
    if (Ch = ':') or (Ch = #0) or (Ch = #13) or (Ch = #10) or
       (Ch = '*') or (Ch = '?') then Exit;
  end;
  if (ExpandFileName(Folder) <> Folder) or not DirExists(Folder) then Exit;
  if ContainsPath(Folder, ExpandConstant('{app}')) or
     ContainsPath(Folder, ExpandConstant('{localappdata}')) or
     ContainsPath(Folder, ExpandConstant('{userappdata}')) or
     ContainsPath(Folder, ExpandConstant('{win}')) or
     ContainsPath(ExpandConstant('{win}'), Folder) then Exit;
  Parent := Folder;
  while Length(Parent) > 3 do
  begin
    // 不跟随联接点、符号链接等重解析点。
    if (GetFileAttributesW(Parent) and $400) <> 0 then Exit;
    Parent := ExtractFileDir(Parent);
  end;
  if DirExists(AddBackslash(Folder) + 'data') then
  begin
    Result := ((GetFileAttributesW(AddBackslash(Folder) + 'data') and $400) = 0)
      and FileExists(AddBackslash(Folder) + 'data\app.db');
    Exit;
  end;
  // 用户安装后尚未启动，只有空目录。
  if not FindFirst(AddBackslash(Folder) + '*', Entry) then Exit;
  try
    repeat
      if (Entry.Name <> '.') and (Entry.Name <> '..') then Exit;
    until not FindNext(Entry);
    Result := True;
  finally
    FindClose(Entry);
  end;
end;

// 只遍历应用管理的子目录。先检查整棵树，再删除，避免误入外部目录。
function ProcessTree(const Folder: String; Remove: Boolean): Boolean;
var
  Entry: TFindRec;
  Child: String;
begin
  Result := False;
  if (GetFileAttributesW(Folder) and $400) <> 0 then Exit;
  if not FindFirst(AddBackslash(Folder) + '*', Entry) then Exit;
  try
    repeat
      if (Entry.Name <> '.') and (Entry.Name <> '..') then
      begin
        if (Entry.Attributes and $400) <> 0 then Exit;
        Child := AddBackslash(Folder) + Entry.Name;
        if (Entry.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then
        begin
          if not ProcessTree(Child, Remove) then Exit;
        end
        else if Remove and not DeleteFile(Child) then Exit;
      end;
    until not FindNext(Entry);
  finally
    FindClose(Entry);
  end;
  Result := not Remove or RemoveDir(Folder);
end;

const
  ManagedDirs = 'projects,config,logs,exports,fonts,tools,backups,temp,data';

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  PointerFile, Folder, Child: String;
  Names: TArrayOfString;
  I, Pass: Integer;
begin
  if CurUninstallStep <> usPostUninstall then Exit;
  if UninstallSilent then Exit;
  if GetEnv('RT_HOME') <> '' then Exit;
  PointerFile := ActivePointer();
  Folder := ReadDataDir(PointerFile);
  if not SafeDataDir(Folder) then Exit;
  if not (SuppressibleMsgBox(
    FmtMessage(CustomMessage('DeleteData'), [Folder, ManagedDirs]),
    mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES) then Exit;
  Names := StringSplit(ManagedDirs, [','], stAll);
  for Pass := 0 to 1 do
  begin
    if (ActivePointer() <> PointerFile) or (ReadDataDir(PointerFile) <> Folder)
       or not SafeDataDir(Folder) then
    begin
      SuppressibleMsgBox(CustomMessage('Changed'), mbInformation, MB_OK, IDOK);
      Exit;
    end;
    for I := 0 to GetArrayLength(Names) - 1 do
    begin
      Child := AddBackslash(Folder) + Names[I];
      if DirExists(Child) and not ProcessTree(Child, Pass = 1) then
      begin
        SuppressibleMsgBox(CustomMessage('Incomplete') + #13#10 + Folder,
          mbError, MB_OK, IDOK);
        Exit;
      end;
    end;
  end;
  if ReadDataDir(PointerFile) = Folder then DeleteFile(PointerFile);
  RemoveDir(Folder);  // 只删除空目录，保留用户放在根目录的其他文件。
end;
