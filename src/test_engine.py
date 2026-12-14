"""Local regression tests. Only synthetic files are created in a temporary directory."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import engine as e
import pymupdf as pdf
from PIL import Image

def fixtures(root):
    root.mkdir(exist_ok=True,parents=True)
    colors = [(0.23,0.22,0.7),(0.1,0.49,0.42),(0.8,0.32,0.21),(0.12,0.29,0.47)]
    with pdf.open() as doc:
        for i,col in enumerate(colors):
            p = doc.new_page(width=420,height=590)
            p.draw_rect((24,26,396,158),color=col,fill=col)
            p.insert_text((46,70),f"Page {i+1}",fontsize=24,color=(1,1,1))
            p.insert_text((46,114),"FIELD NOTES",fontsize=13,color=(1,1,1))
            p.insert_text((28,205),"Sample document 1234",fontsize=24)
            for x in range(8):
                y=244+x*25
                p.draw_line((28,y),(390-(x%4)*25,y),color=(0.8,0.8,0.85),width=6)
            p.insert_text((28,505),"This is a fictional example.",fontsize=14)
        doc.save(root/"Field notes.pdf")
        doc[0].get_pixmap(dpi=200).save(root/"Scan.png")
        doc[1].get_pixmap(dpi=160).save(root/"Cover.jpg")
        doc[2].get_pixmap(dpi=160).save(root/"Map.png")
    im=Image.open(root/"Map.png")
    im.save(root/"Set.tiff",save_all=True,append_images=[Image.open(root/"Scan.png")])
    im.close()

class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.r=Path(cls.temp.name)
        fixtures(cls.r)
        cls.a=e.inspect(cls.r/"Field notes.pdf")
        cls.b=e.inspect(cls.r/"Scan.png")
        cls.c=e.inspect(cls.r/"Cover.jpg")
        cls.d=e.inspect(cls.r/"Set.tiff")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def task(self,tool,source,**kw):
        return e.run(tool,source,{"name":"Koe Ää ۱","dest":self.r,**kw})

    def test_merge_images_range(self):
        from dataclasses import replace
        p=self.task("join",[self.b,replace(self.a,subset="4,2-3"),self.c,self.d])[0]
        with pdf.open(p) as doc:
            self.assertEqual(len(doc),7)
            self.assertIn("Page 4",doc[1].get_text())
            self.assertIn("Page 2",doc[2].get_text())
        self.assertEqual(e.inspect(self.a.path).count,4)

    def test_split(self):
        self.assertEqual(len(self.task("split",[self.a])),4)
        self.assertEqual(len(self.task("split",[self.a],n=3)),2)
        paths=self.task("split",[self.a],mode=2,ranges="2-1,4")
        self.assertEqual([e.inspect(x).count for x in paths],[2,1])
        with pdf.open(self.task("split",[self.a],mode=1,ranges="4,1,2")[0]) as doc:
            self.assertIn("Page 4",doc[0].get_text())
        with self.assertRaises(e.Problem):
            self.task("split",[self.a],mode=2,ranges="0-3,5")

    def test_pages(self):
        with pdf.open(self.task("pages",[self.a],layout=[(2,1),(1,3)])[0]) as doc:
            self.assertIn("Page 3",doc[0].get_text())
            self.assertEqual(doc[1].rotation,270)
            self.assertEqual(len(doc),2)

    def test_password(self):
        key="Salainen 123!"
        path=self.task("lock",[self.a],key=key,confirm=key)[0]
        with self.assertRaises(e.PasswordRequired):
            e.inspect(path,'wrong')
        src=e.inspect(path,key)
        self.assertEqual(e.inspect(self.task('lock',[src],mode=1)[0]).count,4)
        with pdf.open(path) as book:
            self.assertTrue(book.authenticate(key))
            self.assertIn("AES",book.metadata["encryption"])

    def test_formats(self):
        from dataclasses import replace
        for fmt in e.FORMATS:
            out=self.task("convert",[replace(self.b,crop=(0,0,0.5,1),turns=1)],fmt=fmt,limit=500)
            with Image.open(out[0]) as im:
                self.assertEqual(im.format, e.FORMATS[fmt])
                self.assertEqual(im.width,500)
        self.assertEqual(len(self.task('render',[self.a],dpi=100,fmt='JPG')),4)
        self.assertEqual(len(self.task('convert',[self.d])),2)

    def test_scan_compress(self):
        for effect in [0,1,2,3]:
            p=self.task("scan",[self.b,self.c],fmt='PDF',effect=effect)[0]
            self.assertEqual(e.inspect(p).count,2)
        for level in range(3):
            p2=self.task("shrink",[e.inspect(p)],mode=level)[0]
            self.assertLessEqual(p2.stat().st_size,p.stat().st_size)
        self.assertTrue(e.preview(self.b,effect=2).startswith(b'\x89PNG'))
        self.assertTrue(e.preview(self.a).startswith(b'\x89PNG'))

    def test_ocr(self):
        p=self.task("ocr",[self.b],mode=0,lang="eng")[0]
        with pdf.open(p) as doc:
            self.assertIn('1234',doc[0].get_text())
        txt=self.task("ocr",[self.b],mode=1,lang="eng")[0]
        self.assertIn('1234',txt.read_text('utf-8-sig'))
        p2=self.task('ocr',[self.a],mode=2)[0]
        self.assertIn('Page 4',p2.read_text('utf-8-sig'))

    def test_safety(self):
        original=self.a.path.read_bytes()
        out=self.task("join",[self.a],name="Field notes")[0]
        self.assertNotEqual(out,self.a.path)
        self.assertEqual(original,self.a.path.read_bytes())
        for s in ("aux","CON","..","a/b","a:b","..\\x","?"):
            with self.assertRaises(e.Problem):
                self.task('join',[self.a],name=s)
        before=set(self.r.iterdir())
        state=[False]
        def progress(step,count,text):
            state[0] = True
        with self.assertRaises(e.Stopped):
            e.run("split",[self.a],{'dest':self.r,'name':'cancel'},progress,lambda:state[0])
        self.assertEqual(before,set(self.r.iterdir()))

if __name__=="__main__":
    unittest.main(verbosity=2)
