"""Package an existing PyInstaller build and the specific project files needed to rebuild it."""
import os
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "dist" / "Paperdock"
ARCHIVE = ROOT / "dist" / "Paperdock-1.0-Windows-x64.zip"

# Limit the source copy to known files. Never zip the working tree recursively.
SOURCE = (
    "README.md", "LICENSE", "build.ps1", "requirements.txt", "Paperdock.code-workspace",
    ".gitignore", ".gitattributes", "src/art.py", "src/engine.py", "src/paperdock.py",
    "src/Paperdock.ico", "src/check_ui.py", "src/test_engine.py", "tools/package.py",
    "docs/User-guide.txt", "docs/preview.png", "src/tessdata/eng.traineddata"
)


def package():
    if not (APP / "Paperdock.exe").is_file():
        raise FileNotFoundError("Run build.ps1 to prepare the Windows application.")
    pending = ARCHIVE.with_suffix(".zip.tmp")
    with ZipFile(pending, "w", compression=ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(APP.rglob("*")):
            if path.is_file():
                z.write(path, "Paperdock/" + path.relative_to(APP).as_posix())
        z.write(ROOT / "docs" / "User-guide.txt", "Paperdock/START-HERE.txt")
        for rel in SOURCE:
            z.write(ROOT / rel, "Paperdock/Source/" + rel)
        for path in sorted((ROOT / "licenses").rglob("*.txt")):
            z.write(path, "Paperdock/Source/" + path.relative_to(ROOT).as_posix())
    with ZipFile(pending) as z:
        failed = z.testzip()
        if failed:
            raise RuntimeError(f"Unable to verify {failed}")
    os.replace(pending, ARCHIVE)
    print(f"Verified package at {ARCHIVE}")


if __name__ == "__main__":
    package()
