; Copyright (c) 2026 Hugo Leal. Todos os direitos reservados. Ver LICENSE.
; Instalador do Hamming para Windows (Inno Setup 6). Monte com o construir.ps1.
; Instala só para o usuário (sem pedir administrador), em %LOCALAPPDATA%\Programs\Hamming.
; Os dados (banco e imagens) ficam em Documentos\Hamming e não são apagados ao desinstalar.

#ifndef Versao
  #define Versao "0.0.0"
#endif

[Setup]
AppId={{6E1B2C5A-9F4D-4C1E-A8B3-48A11F0C7D21}
AppName=Hamming
AppVersion={#Versao}
AppVerName=Hamming {#Versao}
AppPublisher=Hugo Leal
AppCopyright=Copyright (c) 2026 Hugo Leal. Todos os direitos reservados.
DefaultDirName={autopf}\Hamming
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
LicenseFile=..\..\LICENSE
OutputDir=..\dist
OutputBaseFilename=Hamming-{#Versao}-instalador
SetupIconFile=..\hamming\web\static\hamming.ico
UninstallDisplayIcon={app}\Hamming.exe
UninstallDisplayName=Hamming
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "Criar um atalho na área de trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "..\dist\Hamming\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Hamming"; Filename: "{app}\Hamming.exe"; Comment: "Gerador de provas"
Name: "{autodesktop}\Hamming"; Filename: "{app}\Hamming.exe"; Comment: "Gerador de provas"; Tasks: atalho

[Run]
Filename: "{app}\Hamming.exe"; Description: "Abrir o Hamming agora"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Fecha o Hamming aberto antes de apagar os arquivos.
Filename: "{sys}\taskkill.exe"; Parameters: "/IM Hamming.exe /F"; Flags: runhidden; RunOnceId: "FecharHamming"
