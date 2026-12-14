"""Paperdock • local document operations. No network or shell commands."""
from __future__ import annotations

import io
import os
import re
import sys
import math
import shutil
import ctypes
import secrets
import tempfile
import warnings
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from contextlib import contextmanager, closing

import pymupdf as pdf
from PIL import Image, ImageOps, ImageFilter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "tessdata"
IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp", ".avif"}
PDF = {".pdf"}
BOTH = IMAGES | PDF
TYPES = {"join": BOTH, "pages": PDF, "split": PDF, "shrink": PDF,
         "lock": PDF, "scan": IMAGES, "render": PDF, "convert": IMAGES, "ocr": BOTH}
SINGLE = {"pages", "split", "lock"}
FORMATS = {"JPG": "JPEG", "PNG": "PNG", "WebP": "WEBP", "TIFF": "TIFF", "BMP": "BMP"}
MAX_PIXELS = 65_000_000
MAX_PAGES = 30_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
warnings.simplefilter("error", Image.DecompressionBombWarning)
pdf.TOOLS.mupdf_display_errors(False)
pdf.TOOLS.mupdf_display_warnings(False)


class Problem(Exception):
    pass


class PasswordRequired(Problem):
    pass


class Stopped(Exception):
    pass


@dataclass
class Source:
    path: Path
    count: int
    size: int
    modified: int
    desc: str
    password: str = field(default="", repr=False)
    subset: str = ""
    turns: int = 0
    crop: tuple | None = None

    @property
    def ispdf(self):
        return self.path.suffix.lower() == ".pdf"

    def indices(self):
        return parse_range(self.subset, self.count)

    def verify(self):
        st = self.path.stat()
        if (st.st_size, st.st_mtime_ns) != (self.size, self.modified):
            raise Problem(f"{self.path.name} changed on disk. Remove it and add it again.")


def local(path):
    path = Path(path).expanduser()
    if os.name == 'nt':
        if str(path).startswith(('\\\\', '//')) or not path.is_absolute():
            raise Problem("Choose a folder or file on a local drive.")
        drive = ctypes.windll.kernel32.GetDriveTypeW
        drive.argtypes = [ctypes.c_wchar_p]
        for p in (path, path.resolve()):
            if str(p).startswith('\\\\') or drive(p.anchor) == 4:
                raise Problem("Network locations are disabled. Choose a local drive.")
    return path.resolve()


def filelabel(name):
    name = str(name).strip()
    if not name or name in ('.','..') or name.endswith('.') or len(name) > 160:
        raise Problem("Enter a short file name without a trailing dot.")
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or re.match(
            r'(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])\s*(\.|$)', name):
        raise Problem("This file name is reserved or contains invalid Windows characters.")
    return name


def human(n):
    if n < 1024:
        return f"{n} B"
    if n < 1024**2:
        return f"{n / 1024:.0f} KB"
    return f"{n / 1024**2:.1f} MB"


def parse_range(value, count):
    """One-based inclusive ranges, preserving order, including reversed ranges."""
    if not value.strip():
        return list(range(count))
    result = []
    for group in value.split(","):
        match = re.fullmatch(r"\s*([0-9]{1,6})\s*(?:-\s*([0-9]{1,6})\s*)?", group)
        if not match:
            raise Problem("Use page numbers and ranges such as 1, 3-5, 8. Leave blank for all pages.")
        start, end = int(match[1]), int(match[2] or match[1])
        if min(start, end) < 1 or max(start, end) > count:
            raise Problem(f"Page numbers must be between 1 and {count}.")
        step = 1 if end >= start else -1
        if len(result) + abs(end - start) + 1 > MAX_PAGES:
            raise Problem("Choose fewer pages for this operation.")
        result.extend(range(start - 1, end - 1 + step, step))
    return result


def split_groups(count, mode, ranges, n):
    if mode == 0:
        return [list(range(i, min(i + n, count))) for i in range(0, count, n)]
    if not ranges.strip():
        raise Problem("Enter the pages to extract.")
    if mode == 1:
        return [parse_range(ranges, count)]
    if len(ranges) > 2048:
        raise Problem("Choose a shorter list of ranges.")
    groups = [parse_range(x, count) for x in ranges.split(",") if x.strip()]
    if len(groups) != len(ranges.split(',')) or sum(map(len, groups)) > MAX_PAGES:
        raise Problem("Use comma-separated page groups, for example 1-3, 4-6, 8.")
    return groups


@contextmanager
def document(path, password):
    with pdf.open(path) as book:
        if not book.is_pdf:
            raise Problem(f"{path.name} is not a valid PDF.")
        if book.needs_pass and (not password or not book.authenticate(password)):
            raise PasswordRequired(path.name)
        if not 0 < book.page_count <= MAX_PAGES:
            raise Problem(f"Open a PDF with between 1 and {MAX_PAGES:,} pages.")
        yield book


def inspect(path, password=""):
    path = local(path)
    st = path.stat()
    if path.suffix.lower() in PDF:
        with document(path, password) as doc:
            count = doc.page_count
            desc = f"PDF   ·   {count} page" + ("s" if count != 1 else "")
    else:
        with Image.open(path) as im:
            count = getattr(im, 'n_frames', 1)
            if count > 1 and im.format != 'TIFF':
                raise Problem("Animated images are unsupported. Choose a still photo or a TIFF scan.")
            if count > MAX_PAGES:
                raise Problem("This scan has too many pages.")
            desc = f"{im.format}   ·   {im.width:,} × {im.height:,}" if count == 1 else f"TIFF   ·   {count} pages"
    return Source(path, count, st.st_size, st.st_mtime_ns, desc, password)


def rgb(im):
    if "A" in im.getbands() or "transparency" in im.info:
        out = Image.new("RGB", im.size, "white")
        im = im.convert("RGBA")
        out.paste(im, mask=im.getchannel("A"))
        return out
    return im.convert("RGB")


def photo(src, i=0, apply=True, effect=0, limit=0):
    with Image.open(src.path) as raw:
        raw.seek(i)
        if raw.width * raw.height > MAX_PIXELS:
            raise Problem("This image is too large. Use a smaller image.")
        if limit and raw.format == 'JPEG':
            raw.draft("RGB", (limit, limit))
        im = ImageOps.exif_transpose(raw)
    if apply and src.crop:
        box = [round(a*b) for a,b in zip(src.crop, im.size * 2)]
        if box[2] <= box[0] or box[3] <= box[1]:
            raise Problem("The crop is too small. Please select a larger area.")
        im = im.crop(box)
    if apply and src.turns % 4:
        im = im.transpose([None,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_180,
                           Image.Transpose.ROTATE_90][src.turns % 4])
    if limit:
        im.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    if effect:
        im = rgb(im)
        if effect >= 2:
            im = im.convert("L")
        im = ImageOps.autocontrast(im, cutoff=(1,3))
        if effect == 3:
            im = im.point(lambda x: 255 if x > 155 else 0, mode="1")
        else:
            im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=4))
    return im


def render(page, dpi=0, limit=0):
    w, h = page.rect.width, page.rect.height
    if w <= 0 or h <= 0:
        raise Problem("Invalid PDF page dimensions.")
    scale = limit / max(w,h) if limit else dpi / 72
    if math.ceil(w * scale) * math.ceil(h * scale) > MAX_PIXELS or max(w,h) * scale > 32000:
        raise Problem("This page is too large at the selected resolution. Lower the DPI and try again.")
    px = page.get_pixmap(matrix=pdf.Matrix(scale,scale), colorspace=pdf.csRGB, alpha=False)
    if dpi:
        px.set_dpi(dpi,dpi)
    return px


def preview(src, idx=0, limit=240, raw=False, effect=0):
    src.verify()
    if src.ispdf:
        with document(src.path,src.password) as doc:
            return render(doc[idx],limit=limit).tobytes("png")
    im = photo(src,idx,not raw,effect,limit)
    stream = io.BytesIO()
    rgb(im).save(stream,format="PNG")
    return stream.getvalue()


def add_photo(doc, src, index, paper, effect):
    im = photo(src,index,effect=effect)
    w, h = im.size
    if paper == 0:
        pw,ph = w * 72/200, h * 72/200
        pw,ph = max(pw,1), max(ph,1)
        margin = 0
    else:
        pw,ph = (595.28,841.89) if paper == 1 else (612,792)
        if w > h:
            pw,ph = ph,pw
        margin = 20
    page = doc.new_page(width=pw, height=ph)
    rect = pdf.Rect(margin,margin,pw-margin,ph-margin)
    stream = io.BytesIO()
    # Re-encode changed images so cropped pixels and original EXIF are excluded.
    if effect == 3:
        im.save(stream,format="PNG")
    elif src.path.suffix.lower() in {".jpg",".jpeg"} or effect in {1,2}:
        rgb(im).save(stream,format='JPEG',quality=94,subsampling=0)
    else:
        rgb(im).save(stream,format="PNG")
    page.insert_image(rect,stream=stream.getvalue(),keep_proportion=True)


def save_photo(im,path,fmt,quality,limit=0,dpi=0):
    if limit:
        im.thumbnail((limit,limit), Image.Resampling.LANCZOS)
    if fmt in ("JPG","BMP"):
        im = rgb(im)
    elif im.mode not in ["1", "RGB", "RGBA", "L", "LA"]:
        im = im.convert("RGBA" if 'transparency' in im.info else "RGB")
    if fmt == "WebP" and max(im.size) > 16383:
        raise Problem("WebP requires a shorter longest side. Choose a resize option.")
    im.info.clear()
    kwargs = {"quality": quality} if fmt in ("JPG","WebP") else {}
    if dpi:
        kwargs["dpi"] = (dpi,dpi)
    if fmt == "TIFF":
        kwargs["compression"] = "tiff_deflate"
    im.save(path, format=FORMATS[fmt], **kwargs)


def copy_pages(out, doc, pages, check):
    # Keep contiguous ranges together so links between those pages can survive.
    start = 0
    while start < len(pages):
        check()
        end = start
        while end+1 < len(pages) and pages[end+1] == pages[end]+1:
            end += 1
        out.insert_pdf(doc,from_page=pages[start],to_page=pages[end],final=int(end+1==len(pages)))
        start = end+1


def write_pdf(doc, path, key="", compress=False):
    params = dict(garbage=4 if compress else 3, deflate=True, use_objstms=1,
                  encryption=pdf.PDF_ENCRYPT_NONE)
    if key:
        params.update(encryption=pdf.PDF_ENCRYPT_AES_256, user_pw=key,
                      owner_pw=secrets.token_hex(20))
    doc.save(path, **params)
    with document(path, key) as test:
        if len(test) != len(doc):
            raise Problem("Page count check failed. No output was saved.")


class Batch:
    """Stage outputs on the target volume. Never replace an existing path."""
    def __init__(self, dest):
        self.dest = local(dest)
        self.dest.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix=".paperdock-",dir=self.dest)
        self.pending = []
        self.saved = []

    def next(self, name, ext):
        desired = filelabel(name) + "." + ext.lower()
        tmp = Path(self.temp.name) / f"{len(self.pending)}.{ext.lower()}"
        self.pending.append((tmp, desired))
        return tmp

    def commit(self):
        for tmp, filename in self.pending:
            dst = self.dest / filename
            num = 1
            while True:
                try:
                    if os.name == "nt":
                        os.rename(tmp, dst)  # On Windows rename fails if the target exists.
                    else:
                        os.link(tmp, dst)
                        tmp.unlink()
                    break
                except FileExistsError:
                    num += 1
                    target = Path(filename)
                    dst = self.dest / f"{target.stem} ({num}){target.suffix}"
            self.saved.append(dst)
        return self.saved

    def close(self):
        self.temp.cleanup()


def languages():
    if not DATA.exists():
        return []
    return sorted(p.stem for p in DATA.glob("*.traineddata") if p.stem not in ("osd","equ"))


def recognize(src, idx, doc, lang, dpi):
    if lang not in languages():
        raise Problem("The selected OCR language data is missing.")
    if src.ispdf:
        px = render(doc[idx],dpi=dpi)
    else:
        im = rgb(photo(src,idx))
        px = pdf.Pixmap(pdf.csRGB,im.width,im.height,im.tobytes(),False)
        px.set_dpi(dpi,dpi)
    return px.pdfocr_tobytes(language=lang,tessdata=str(DATA))


def run(tool, sources, opts, progress=lambda a,b,c:None, stopped=lambda:False):
    if not sources:
        raise Problem("Choose at least one file.")
    if tool in SINGLE and len(sources) != 1:
        raise Problem("Choose a single PDF.")
    for src in sources:
        src.verify()
        if src.path.suffix.lower() not in TYPES[tool]:
            raise Problem("This file type is unsupported for the selected tool.")
    def check():
        if stopped():
            raise Stopped()
    def report(step, count, text):
        check()
        progress(step, count, text)
    name = filelabel(opts["name"])
    one = sources[0]
    multi = len(sources) > 1
    paper = opts.get("paper",1)
    effect = opts.get("effect",0)
    dpi = opts.get("dpi",200)
    fmt = opts.get("fmt","PNG")
    quality = opts.get("quality",90)
    mode = opts.get("mode",0)
    def label(n, src):
        return f"{name}-{n+1:02d}-{src.path.stem[:90]}" if multi else name
    def save(doc, title, key="", compress=False):
        check()
        write_pdf(doc, batch.next(title,"pdf"),key,compress)
    with closing(Batch(opts["dest"])) as batch:
        if tool == "join" or (tool == "scan" and fmt == "PDF"):
            with pdf.open() as out:
                total = sum(len(s.indices()) for s in sources)
                done = 0
                for src in sources:
                    pages = src.indices()
                    report(done,total,src.path.name)
                    if src.ispdf:
                        with document(src.path,src.password) as doc:
                            copy_pages(out,doc,pages,check)
                        done += len(pages)
                    else:
                        for idx in pages:
                            report(done,total,src.path.name)
                            add_photo(out,src,idx,paper,effect)
                            done += 1
                save(out,name)
        elif tool == "pages":
            layout = opts['layout']
            if not layout:
                raise Problem("Keep at least one page.")
            with document(one.path,one.password) as doc:
                report(0,1,"Rearranging pages")
                doc.select([x for x,r in layout])
                for i,(idx,r) in enumerate(layout):
                    check()
                    if r:
                        pg = doc[i]
                        pg.set_rotation((pg.rotation+90*r)%360)
                save(doc,name)
        elif tool == "split":
            groups = split_groups(one.count,mode,opts.get("ranges",""),opts.get("n",1))
            with document(one.path,one.password) as doc:
                for i, pages in enumerate(groups):
                    report(i,len(groups),f"Creating PDF {i+1} of {len(groups)}")
                    with pdf.open() as out:
                        copy_pages(out,doc,pages,check)
                        save(out,name if len(groups)==1 else f"{name}-{i+1:03d}")
        elif tool == "lock":
            key = opts.get("key","")
            if mode == 0:
                if not key.strip() or len(key.encode('utf-8')) > 40 or "\x00" in key:
                    raise Problem("Use a nonblank password up to 40 UTF-8 bytes long.")
                if key != opts.get("confirm"):
                    raise Problem("The two passwords do not match.")
            elif not one.password:
                raise Problem("Choose a password-protected PDF to make an unlocked copy.")
            with document(one.path,one.password) as doc:
                report(0,1,"Saving PDF")
                save(doc,name,key if not mode else "")
        elif tool == "shrink":
            for i,src in enumerate(sources):
                report(i,len(sources),src.path.name)
                with document(src.path,src.password) as doc:
                    if mode:
                        density,q = [(0,0),(160,82),(100,68)][mode]
                        doc.rewrite_images(dpi_threshold=density+30,dpi_target=density,
                                          quality=q,bitonal=False)
                    save(doc,label(i,src),compress=True)
                    path = batch.pending[-1][0]
                    if not src.password and path.stat().st_size >= src.size:
                        shutil.copyfile(src.path,path)
        elif tool in ("convert","scan","render"):
            total = sum(len(s.indices()) for s in sources)
            done = 0
            for i,src in enumerate(sources):
                pages = src.indices()
                title = label(i,src)
                def convert_frame(image, num):
                    stem = title if len(pages)==1 else f"{title}-{num+1:03d}"
                    save_photo(image,batch.next(stem,fmt),fmt,quality,opts.get('limit',0),
                               dpi if src.ispdf else 0)
                if src.ispdf:
                    with document(src.path,src.password) as doc:
                        for j,idx in enumerate(pages):
                            report(done,total,f"{src.path.name}  ·  Page {idx+1}")
                            px = render(doc[idx],dpi=dpi)
                            im = Image.frombytes("RGB",(px.width,px.height),px.samples)
                            del px
                            convert_frame(im,j)
                            del im
                            done += 1
                else:
                    for j,idx in enumerate(pages):
                        report(done,total,src.path.name)
                        convert_frame(photo(src,idx,effect=effect),j)
                        done += 1
        elif tool == "ocr":
            from contextlib import nullcontext
            total = sum(len(s.indices()) for s in sources)
            done = 0
            with pdf.open() as out:
                texts = []
                for src in sources:
                    if mode == 2 and not src.ispdf:
                        raise Problem("Extract existing text works on PDFs only. Choose OCR for photos.")
                    context = document(src.path,src.password) if src.ispdf else nullcontext()
                    with context as doc:
                        for idx in src.indices():
                            report(done,total,f"Reading page {done+1} of {total}")
                            if mode == 2:
                                texts.append(doc[idx].get_text(sort=True))
                            else:
                                data = recognize(src,idx,doc,opts["lang"],dpi)
                                with pdf.open(stream=data,filetype="pdf") as layer:
                                    if mode == 0:
                                        out.insert_pdf(layer)
                                    else:
                                        texts.append(layer[0].get_text(sort=True))
                            done += 1
                if mode == 0:
                    save(out,name)
                else:
                    text = "\n\n".join(texts)
                    if not text.strip():
                        raise Problem("No readable text found. Try OCR with a clear scan in the correct language.")
                    batch.next(name,"txt").write_text(text,encoding="utf-8-sig")
        else:
            raise Problem("Unknown operation.")
        report(1,1,"Finishing")
        try:
            return batch.commit()
        except OSError as err:
            if batch.saved:
                raise Problem(f"Could only save {len(batch.saved)} files. Check the output folder.\n{err}") from err
            raise
