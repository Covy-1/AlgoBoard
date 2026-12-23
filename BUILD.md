# 从源码构建 Windows x64 安装包

在 Windows x64 新建空白构建目录 build 和其子目录 payload。请使用独立构建目录，安装器会收录 payload 中的所有文件。以下路径均相对源码根目录。

1. 从 THIRD_PARTY.md 所列来源取得组件。把 Python 嵌入式包解压到 build/payload/runtime，把 w64devkit 解压到 build/payload/w64devkit。确认 runtime/pythonw.exe 和 w64devkit/bin/g++.exe 存在。
2. 准备 Azul Zulu JDK 17、NSIS 3.11 和用于打包的 Python 3。将 JDK bin 和 NSIS 加入本次构建进程的 PATH。
3. 在 PowerShell 中执行以下命令。输出为 build/Covy-Setup-x64.exe。

```powershell
jlink --add-modules java.se,jdk.compiler,jdk.jdi,jdk.jdwp.agent,jdk.charsets,jdk.unsupported,jdk.zipfs,jdk.crypto.ec --strip-debug --no-man-pages --no-header-files --output build/payload/jdk
javac -d build/payload BoardJDI.java
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /win32icon:logo.ico /out:build\payload\Covy.exe Launcher.cs
python package.py build/payload (Get-Command makensis.exe).Source
```

发布前检查第三方许可及对应源码提供要求，核对安装包文件清单，在干净的 Windows 环境验证并按需签名。不要将安装包直接提交到 Git 历史。
