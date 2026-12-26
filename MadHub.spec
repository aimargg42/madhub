# Genera dist/MadHub.exe: pyinstaller MadHub.spec
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

VERSION = "0.2.3"
numbers = tuple(int(x) for x in VERSION.split(".")) + (0,)

a = Analysis(
    ["main.py"],
    datas=[("icon.ico", ".")],
    hiddenimports=["hid"],
    excludes=["tkinter", "unittest", "pydoc", "ssl", "_ssl", "PySide6.QtQml", "PySide6.QtQuick"],
)

# Partes de Qt que la aplicación no usa.
UNUSED = ("opengl32sw", "qt6qml", "qt6quick", "qt6pdf", "qt6svg", "qt6virtualkeyboard", "qt6opengl",
          "libcrypto", "libssl", "/tls/", "/networkinformation/", "/generic/",
          "qdirect2d", "qminimal", "qoffscreen", "qjpeg", "qwebp", "qtiff", "qpdf", "qsvg")


def needed(entry):
    name = "/" + entry[0].replace("\\", "/").lower()
    if "/translations/" in name:
        return name.endswith("/qtbase_es.qm")
    return not any(part in name for part in UNUSED)


a.binaries = [x for x in a.binaries if needed(x)]
a.datas = [x for x in a.datas if needed(x)]

version = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        StringFileInfo([StringTable("0C0A04B0", [
            StringStruct("FileDescription", "MadHub"),
            StringStruct("ProductName", "MadHub"),
            StringStruct("FileVersion", VERSION),
            StringStruct("ProductVersion", VERSION),
            StringStruct("Comments", "Aplicación no oficial para el MadMouse Neo y el KatBoard Neo"),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0C0A, 1200])]),
    ],
)

exe = EXE(
    PYZ(a.pure), a.scripts, a.binaries, a.datas,
    name="MadHub", icon="icon.ico", version=version, console=False, upx=False,
)
