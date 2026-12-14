import os,sys
os.environ['QT_QPA_PLATFORM']='windows'
from pathlib import Path
from PyQt5.QtTest import QTest
import paperdock as p
from test_engine import fixtures
import tempfile
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QDialog
from PyQt5.QtGui import QPixmap
p.ask=lambda *a:True
def fail(owner,txt,*args):
    print('UI ERROR:',txt,flush=True)
    raise RuntimeError(txt)
p.show_error=fail
app=p.application()
class SilentWork(p.Working):
    def __init__(self,*args):
        super().__init__(*args)
        self.setAttribute(p.Qt.WA_DontShowOnScreen,True)
p.Working=SilentWork
w=p.Desk()
w.resize(1120,790)
w.setAttribute(p.Qt.WA_DontShowOnScreen,True)
w.show()
out=Path(__file__).resolve().parents[1]/"review"
out.mkdir(exist_ok=True)
def grab(name):
    QTest.qWait(130)
    app.processEvents()
    w.grab().save(str(out/(name+'.png')))
    print(name,w.size(),w.stack.size(),flush=True)
grab("home")
with tempfile.TemporaryDirectory() as t:
    a=Path(t)
    fixtures(a)
    w.dest=a/'copies'
    pdf=a/'Field notes.pdf'
    photo=a/'Scan.png'
    for k in p.TOOLS:
        w.switch(k)
        if k=='join':
            w.add([pdf,photo,a/'Cover.jpg'])
            w.shift(1)
            w.files.setCurrentRow(0)
            w.rotate()
            assert w.selected().turns==1
            w.files.setCurrentRow(1)
        elif k in ['convert','scan','ocr']:
            w.add([photo])
        else:
            w.add([pdf])
        if k=='lock':
            for key in ['key','confirm']:
                w.fields[key].setText('Treat 123!')
        if k=='pages':
            w.shift(1)
            w.rotate()
            print(w.options_dict(),flush=True)
            assert w.options_dict()['layout'][1]==(0,1)
        QTest.qWait(170)
        grab(k)
        good=[]
        def success(paths,sources):
            good.extend(paths)
        w.success=success
        w.run_task()
        print('exported',k,len(good),flush=True)
        assert good and all(x.exists() for x in good)
        w.dirty=False
    w.switch('split')
    w.resize(920,625)
    w.add([pdf])
    w.fields['mode'].setCurrentIndex(2)
    grab('small')
    w.dirty=False
    w.switch('join')
    grab("tiny")
    w.close()
print("UI SMOKE TEST PASSED")
