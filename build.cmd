@echo off
setlocal
cd /d "%~dp0"
if not exist build mkdir build
cd build
cl /nologo /std:c++17 /EHsc /O2 /MT /W4 /DSELFTEST ..\loader.cpp /Fe:check.exe || exit /b 1
cl /nologo /std:c++17 /EHsc /O2 /MT /W4 /LD ..\loader.cpp /link /OUT:RpfLoaderVI.asi || exit /b 1
