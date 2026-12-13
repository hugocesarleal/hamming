# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
# Cria (ou refaz) o atalho "Hamming" na área de trabalho, com o ícone do programa.
# O atalho abre o Hamming sem janela preta; ele fecha pelo botão "Encerrar o Hamming".
# Com -Perguntar (usado pelo Iniciar Hamming): se o atalho não existe, pergunta antes.
param([switch]$Perguntar)
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $raiz ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) {
    Write-Host "Abra o Hamming uma vez pelo Iniciar Hamming antes de criar o atalho."
    exit 1
}
$areaDeTrabalho = [Environment]::GetFolderPath("Desktop")
$caminho = Join-Path $areaDeTrabalho "Hamming.lnk"
if ($Perguntar) {
    if (Test-Path $caminho) { exit 0 }
    Add-Type -AssemblyName System.Windows.Forms
    $resposta = [System.Windows.Forms.MessageBox]::Show(
        "Ainda não há um atalho do Hamming na área de trabalho.`n`nQuer criar agora? Assim você abre o programa com dois cliques no ícone.",
        "Hamming", "YesNo", "Question")
    if ($resposta -ne "Yes") { exit 0 }
}
$atalho = (New-Object -ComObject WScript.Shell).CreateShortcut($caminho)
$atalho.TargetPath = $pythonw
$atalho.Arguments = "-m hamming"
$atalho.WorkingDirectory = $raiz
$atalho.IconLocation = (Join-Path $raiz "hamming\web\static\hamming.ico") + ",0"
$atalho.Description = "Hamming: gerador de provas"
$atalho.Save()
Write-Host "Atalho criado: $caminho"
