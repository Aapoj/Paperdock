# Paperdock

A local Windows desktop app for PDFs, photos and scans. Paperdock processes files on your computer and writes separate copies. No account or internet connection is needed to run it.

![Paperdock showing a PDF and three sample images in the merge window](docs/preview.png)

## How this project was built

I wanted to combine PDFs and clean up scans without uploading sensitive documents to a website. I set the requirements and chose the initial focus on PDFs, scans and photos. OpenAI Codex generated the application code, interface and automated tests, then ran the tests on Windows using sample documents.

## Features

- Merge PDFs and photos, select page ranges, reorder pages and rotate or remove them.
- Split PDFs by page count or custom ranges and export individual pages as images.
- Compress PDFs and create password-protected copies.
- Crop and enhance scans, convert images in batches and resize photos.
- Create searchable PDFs or extract text with the included English OCR model.

See the [user guide](docs/User-guide.txt) for formats, keyboard shortcuts and workflow examples.

## Run on Windows

Use 64-bit Python 3.13. In PowerShell, open the repository root and run the following commands. The first dependency installation usually needs internet access.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\paperdock.py
```

If your current Python environment already has the listed dependencies, run `python src\paperdock.py`. The included VS Code workspace also has Run and Test tasks using the `python` on your PATH.

## Verify the app

Run the following commands with the project environment active or replace `python` with `.\.venv\Scripts\python.exe`.

```powershell
python src\test_engine.py
python src\check_ui.py
python src\paperdock.py --self-test
```

The tests generate synthetic documents. The GUI check runs each tool in a hidden window and writes screenshots under the ignored `review` folder. The self-test checks image codecs, OCR, file loading and PDF export. It exits with code zero on success.

## Build the portable app

Activate the project environment in PowerShell, then run the build from the repository root.

```powershell
.\.venv\Scripts\Activate.ps1
.\build.ps1
```

The script rebuilds `dist\Paperdock`, tests the executable and creates a ZIP in `dist`. Keep your own files outside the generated directories. The build is unsigned. Keep the executable and its `_internal` directory together. The ZIP includes the source, guide and notices. Before distributing a Windows build, check the exact files that PyInstaller collected, include their license notices and provide access to the corresponding source where required.

## Source layout

| Path | Purpose |
| --- | --- |
| [src/paperdock.py](src/paperdock.py) | Desktop interface, file queue and processing worker |
| [src/engine.py](src/engine.py) | PDF, image and OCR operations |
| [src/art.py](src/art.py) | Interface styles and original vector drawings |
| [src/tessdata](src/tessdata) | Bundled English OCR data |
| [src/test_engine.py](src/test_engine.py) | Processing tests |
| [src/check_ui.py](src/check_ui.py) | Windows interface checks |
| [build.ps1](build.ps1) and [tools/package.py](tools/package.py) | Build and package the desktop app |

## Handling sensitive documents

Keep personal files outside the Git working tree. Git ignores common document formats and generated output, but review staged changes before committing. Use a private, unsynced folder for input and output. Other software on the computer may sync or back up local files. Paperdock does not provide secure redaction. Always review OCR and edited PDFs before sharing.

## License

Paperdock is distributed under [GNU AGPL version 3](LICENSE). Third-party components have their own licenses. See [credits](licenses/CREDITS.txt) and the [English OCR model license](licenses/Tesseract-Apache-2.0.txt).
