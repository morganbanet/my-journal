; Inno Setup script for My Journal, styled like the journal's Classic theme.
; Build it with build.ps1, which makes the files it needs first.
#ifndef AppVersion
  #define AppVersion "1.4.0"
#endif
#define AppExe "my-journal.exe"

[Setup]
; same id as every earlier build (My Journal and Deer Journal), so this installs over them as an update
AppId={{8F3A6C2E-5B1D-4E7A-9C3F-2D6B8E1A4C70}
AppName=My Journal
AppVersion={#AppVersion}
AppVerName=My Journal {#AppVersion}
AppPublisher=My Journal
VersionInfoVersion={#AppVersion}
VersionInfoDescription=My Journal setup
; installs for just this user, no admin rights needed (people can still choose all users)
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\My Journal
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=my-journal-setup-{#AppVersion}
SetupIconFile=build\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName=My Journal
WizardStyle=modern
; show the welcome page, with the book-cover picture
DisableWelcomePage=no
WizardImageFile=build\wizard-large.bmp,build\wizard-large-2x.bmp
WizardSmallImageFile=build\wizard-small.bmp,build\wizard-small-2x.bmp
WizardImageStretch=no
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; the app holds one of these while it runs, so setup can ask to close it before updating or removing it
AppMutex=MyJournalAppMutex,DeerJournalAppMutex
CloseApplications=yes

; Explorer shows .myjournal files with the book icon and "My Journal" as their type
ChangesAssociations=yes

[Tasks]
Name: "desktopicon"; Description: "Put a shortcut on the desktop"; GroupDescription: "Shortcuts:"

[InstallDelete]
; left over from earlier builds
Type: files; Name: "{app}\My Journal.exe"
Type: files; Name: "{app}\deer-journal.exe"
Type: files; Name: "{autoprograms}\Deer Journal.lnk"
Type: files; Name: "{autodesktop}\Deer Journal.lnk"
; ...and from when My Journal kept logins too (until 1.3.11)
Type: files; Name: "{app}\my-journal-autofill.exe"
Type: filesandordirs; Name: "{app}\browser-extension"
Type: filesandordirs; Name: "{app}\_internal\words"

[Files]
Source: "build\dist\my-journal\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\My Journal"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\My Journal"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Open My Journal now"; Flags: nowait postinstall skipifsilent

[Registry]
; the app adds itself here for "Start with Windows"; uninstalling takes it out again
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "MyJournal"; Flags: uninsdeletevalue dontcreatekey
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "DeerJournal"; Flags: uninsdeletevalue dontcreatekey
; earlier versions told the browsers where an autofill helper was; the app takes that out, and so does uninstalling
Root: HKCU; Subkey: "Software\Google\Chrome\NativeMessagingHosts\com.myjournal.autofill"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "Software\Chromium\NativeMessagingHosts\com.myjournal.autofill"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "Software\Microsoft\Edge\NativeMessagingHosts\com.myjournal.autofill"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "Software\Mozilla\NativeMessagingHosts\com.myjournal.autofill"; Flags: uninsdeletekey dontcreatekey
; the journal and backup files: book icon, "My Journal" in Explorer's Type column (removed on uninstall)
Root: HKA; Subkey: "Software\Classes\.myjournal"; ValueType: string; ValueName: ""; ValueData: "MyJournal.File"; Flags: uninsdeletevalue uninsdeletekeyifempty
Root: HKA; Subkey: "Software\Classes\MyJournal.File"; ValueType: string; ValueName: ""; ValueData: "My Journal"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\MyJournal.File\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"",0"

[Messages]
WelcomeLabel1=Welcome to My Journal
WelcomeLabel2=A journal for your desktop, shaped like a leather-bound book.%n%nThis will install My Journal {#AppVersion} on your computer.
FinishedHeadingLabel=All done
FinishedLabel=My Journal is installed. It lives in the system tray, by the clock, and your journal is kept privately in your own Windows account.

[Code]
// Classic theme colours. Inno takes colours as $BBGGRR.
const
  Paper   = $E9F6FB;   // #fbf6e9 cream page
  Leather = $222F5B;   // #5b2f22 chestnut leather
  Ink     = $6A3025;   // #25306a navy ink
  Pencil  = $70828C;   // #8c8270 pencil grey
  Gold    = $639AC7;   // #c79a63 stitching

procedure Hand(F: TFont; Size: Integer; Color: TColor);
begin
  F.Name := 'Ink Free';
  F.Size := Size;
  F.Color := Color;
end;

procedure Script(F: TFont; Size: Integer; Color: TColor);
begin
  F.Name := 'Segoe Script';
  F.Size := Size;
  F.Style := [];
  F.Color := Color;
end;

procedure InitializeWizard;
begin
  WizardForm.Color := Paper;
  WizardForm.InnerPage.Color := Paper;
  WizardForm.WelcomePage.Color := Paper;
  WizardForm.FinishedPage.Color := Paper;

  // the header strip is the book's leather cover, with cream lettering
  WizardForm.MainPanel.Color := Leather;
  Script(WizardForm.PageNameLabel.Font, 11, Paper);
  Hand(WizardForm.PageDescriptionLabel.Font, 10, Gold);

  Script(WizardForm.WelcomeLabel1.Font, 17, Ink);
  Hand(WizardForm.WelcomeLabel2.Font, 11, Ink);
  Script(WizardForm.FinishedHeadingLabel.Font, 17, Ink);
  Hand(WizardForm.FinishedLabel.Font, 11, Ink);
  Hand(WizardForm.SelectDirLabel.Font, 11, Ink);
  Hand(WizardForm.SelectDirBrowseLabel.Font, 10, Ink);
  Hand(WizardForm.ReadyMemo.Font, 10, Ink);
  Hand(WizardForm.TasksList.Font, 10, Ink);
  Hand(WizardForm.RunList.Font, 10, Ink);
  Hand(WizardForm.SelectTasksLabel.Font, 11, Ink);
  // the handwriting is taller than Windows' font: give the tasks text room for its second line
  WizardForm.SelectTasksLabel.Height := WizardForm.SelectTasksLabel.Height + ScaleY(12);
  WizardForm.TasksList.Top := WizardForm.TasksList.Top + ScaleY(12);
  WizardForm.TasksList.Height := WizardForm.TasksList.Height - ScaleY(12);
  Hand(WizardForm.ReadyLabel.Font, 11, Ink);
  Hand(WizardForm.DiskSpaceLabel.Font, 10, Pencil);
  Hand(WizardForm.StatusLabel.Font, 11, Ink);
  Hand(WizardForm.FilenameLabel.Font, 9, Pencil);

  WizardForm.DirEdit.Color := Paper;
  WizardForm.TasksList.Color := Paper;
  WizardForm.ReadyMemo.Color := Paper;
  WizardForm.RunList.Color := Paper;
end;
