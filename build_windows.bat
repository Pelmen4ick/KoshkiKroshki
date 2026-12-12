@echo off
setlocal
cd /d "%~dp0"
set GOOS=windows
set GOARCH=amd64
set CGO_ENABLED=0
echo Running gameplay and embedded asset tests...
go test ./...
if errorlevel 1 exit /b 1
echo Running static analysis...
go vet ./...
if errorlevel 1 exit /b 1
echo Building Windows x64 GUI...
go build -trimpath -ldflags="-H=windowsgui -s -w" -o KoshkiKroshki.exe .
if errorlevel 1 exit /b 1
echo Building Windows x64 diagnostic console version...
go build -trimpath -ldflags="-s -w" -o KoshkiKroshki_v13_Debug.exe .
if errorlevel 1 exit /b 1
echo Build complete.
echo GUI: KoshkiKroshki.exe
echo Diagnostic: KoshkiKroshki_v13_Debug.exe
echo For diagnostics run START_WITH_LOG.bat.
