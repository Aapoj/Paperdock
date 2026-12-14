"""Paperdock • a portable, offline Windows document workspace."""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from dataclasses import replace

from PyQt5.QtCore import Qt, QSize, QTimer, QRect, QPoint, QThread, pyqtSignal, QUrl, QMimeData
from PyQt5.QtGui import QDrag
from PyQt5.QtWidgets import (QApplication,QWidget,QFrame,QDialog,QLabel,QLineEdit,QSpinBox,
    QPushButton,QListWidget,QListWidgetItem,QFileDialog,QInputDialog,QMessageBox,QHBoxLayout,
    QVBoxLayout,QSizePolicy,QStackedWidget,QAbstractItemView,QComboBox,QProgressBar,
    QStyleOptionComboBox,QStyle,QShortcut,QListView,QStyledItemDelegate)
from PyQt5.QtGui import (QIcon,QColor,QPixmap,QPainter,QPen,QFont,QTransform,QKeySequence,
                         QDesktopServices,QPolygon)

import engine as e
from art import icon,logo,artwork,STYLE,INK,MUTE,PURPLE

# Sidebar label, heading, explanation, output stem, action
TOOLS = {
    'join':('Merge to PDF','Merge to PDF','Combine PDFs, photos and scans into one document.','Combined','Create PDF'),
    'pages':('Organize pages','Organize pages','Drag pages into order, rotate them or remove the ones you don’t need.','Organized','Save PDF'),
    'split':('Split & extract','Split & extract','Save individual pages, split into groups or extract a custom selection.','Extracted','Split PDF'),
    'shrink':('Compress PDF','Compress PDF','Reduce file size while keeping text and vector graphics intact.','Compressed','Compress'),
    'lock':('Protect PDF','Protect PDF','Set an opening password or save a copy of a PDF you can unlock.','Protected','Save PDF'),
    'scan':('Clean up scans','Clean up scans','Trim borders, rotate photos and improve contrast before exporting.','Cleaned','Save scans'),
    'ocr':('Recognize text','Recognize text','Make scans searchable or save text from PDFs and images.','Recognized','Recognize text'),
    'render':('PDF to images','PDF to images','Save each selected page as a separate image.','Page','Export images'),
    'convert':('Convert images','Convert images','Change format, resize and adjust quality for a batch of photos.','Converted','Convert images'),
}

def layout(obj=None,h=False,margin=0,space=8):
    result=(QHBoxLayout if h else QVBoxLayout)(obj)
    result.setContentsMargins(*(margin if isinstance(margin,tuple) else (margin,)*4))
    result.setSpacing(space)
    return result

def frame(name):
    w=QFrame()
    w.setObjectName(name)
    return w

def label(text="",style="",wrap=False):
    w=QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(style)
    w.setWordWrap(wrap)
    return w

def btn(text,action=None,style="",symbol=None,tip="",color=None):
    b=QPushButton(text)
    b.setObjectName(style)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    if action:
        b.clicked.connect(action)
    if symbol:
        b.setIcon(icon(symbol,color or ("#fff" if style=="primary" else MUTE)))
        b.setIconSize(QSize(18,18))
        if text:
            b.setText(" "+text)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    return b

def glyph(key,color=MUTE,size=18):
    w=label()
    w.setPixmap(icon(key,color,size).pixmap(QSize(size,size)))
    return w

def cropped(text,widget,width):
    return widget.fontMetrics().elidedText(text,Qt.ElideMiddle,max(40,width))

def show_error(parent,text,title="Check your files"):
    b=QMessageBox(QMessageBox.Warning,title,"",QMessageBox.Ok,parent)
    b.setTextFormat(Qt.PlainText)
    b.setText(str(text)[:1400])
    b.exec_()

def ask(parent,title,text):
    b=QMessageBox(QMessageBox.Question,title,"",QMessageBox.Yes|QMessageBox.Cancel,parent)
    b.setTextFormat(Qt.PlainText)
    b.setText(text)
    b.setDefaultButton(QMessageBox.Cancel)
    return b.exec_()==QMessageBox.Yes

def problem(err):
    if isinstance(err,PermissionError):
        return "Access denied. Close any open output file or choose another folder."
    if isinstance(err,FileNotFoundError):
        return "The selected file or location is missing. Add the file again."
    if isinstance(err,MemoryError):
        return "Out of memory. Try a smaller batch or a lower resolution."
    return str(err)[:600] or "Unable to process the file. Try another copy."

class Choice(QComboBox):
    def __init__(self,choices,current=0):
        super().__init__()
        self.addItems(choices)
        self.setCurrentIndex(current)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.setMinimumWidth(75)
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(MUTE),1.6,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        x,y=self.width()-17,self.height()//2
        p.drawPolyline(QPolygon([QPoint(x-4,y-2),QPoint(x,y+2),QPoint(x+4,y-2)]))
    def wheelEvent(self,event):
        event.ignore()

def pix(data):
    pm=QPixmap()
    pm.loadFromData(data)
    return pm

class CropView(QWidget):
    def __init__(self,source):
        super().__init__()
        self.pm=pix(e.preview(source,0,1800,True))
        self.selection=source.crop
        self.start=None
        self.setCursor(Qt.CrossCursor)
        self.setMinimumSize(360,270)
    def target(self):
        size=self.pm.size().scaled(self.size(),Qt.KeepAspectRatio)
        return QRect((self.width()-size.width())//2,(self.height()-size.height())//2,size.width(),size.height())
    def unit(self,p):
        r=self.target()
        return (min(1,max(0,(p.x()-r.x())/r.width())),min(1,max(0,(p.y()-r.y())/r.height())))
    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.start=self.unit(event.pos())
    def mouseMoveEvent(self,event):
        if self.start is not None:
            x,y=self.start
            a,b=self.unit(event.pos())
            if abs(a-x)>.015 and abs(b-y)>.015:
                self.selection=(min(a,x),min(b,y),max(a,x),max(b,y))
                self.update()
    def mouseReleaseEvent(self,event):
        self.mouseMoveEvent(event)
        self.start=None
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r=self.target()
        p.drawPixmap(r,self.pm)
        if self.selection:
            x,y,a,b=self.selection
            box=QRect(r.x()+round(x*r.width()),r.y()+round(y*r.height()),
                      round((a-x)*r.width()),round((b-y)*r.height()))
            p.fillRect(r,QColor(11,14,30,152))
            p.save()
            p.setClipRect(box)
            p.drawPixmap(r,self.pm)
            p.restore()
            p.setPen(QPen(QColor("#816aff"),3))
            p.drawRect(box)
    def reset(self):
        self.selection=None
        self.update()

class Viewer(QDialog):
    def __init__(self,parent,src,idx,rotation=0,effect=0,fixed=False):
        super().__init__(parent)
        self.setWindowTitle("Preview • Paperdock")
        self.resize(790,min(QApplication.primaryScreen().availableGeometry().height()-110,820))
        self.src,self.idx,self.rot,self.effect=src,idx,rotation,effect
        v=layout(self,margin=20,space=14)
        top=layout(h=True)
        top.addWidget(label(cropped(src.path.name,self,550),"strong"),1)
        top.addWidget(btn("Done",self.accept))
        v.addLayout(top)
        self.image=label()
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        v.addWidget(self.image,1)
        bottom=layout(h=True)
        self.back=btn("",lambda:self.move_page(-1),"","left","Previous page")
        self.next=btn("",lambda:self.move_page(1),"","right","Next page")
        self.counter=label("","caption")
        bottom.addStretch()
        for w in [self.back,self.counter,self.next]:
            bottom.addWidget(w)
        bottom.addStretch()
        v.addLayout(bottom)
        if fixed or src.count==1:
            self.back.hide()
            self.next.hide()
        else:
            QShortcut(QKeySequence(Qt.Key_Left),self,activated=lambda:self.move_page(-1))
            QShortcut(QKeySequence(Qt.Key_Right),self,activated=lambda:self.move_page(1))
        self.move_page(0)

    def move_page(self,step):
        self.idx=max(0,min(self.idx+step,self.src.count-1))
        self.back.setEnabled(self.idx>0)
        self.next.setEnabled(self.idx<self.src.count-1)
        self.counter.setText(f"Source page {self.idx+1} of {self.src.count}")
        try:
            self.pm=pix(e.preview(self.src,self.idx,1750,effect=self.effect))
            if self.rot:
                self.pm=self.pm.transformed(QTransform().rotate(90*self.rot),Qt.SmoothTransformation)
            self.scale()
        except Exception as err:
            self.pm=None
            self.image.setText(problem(err))
    def scale(self):
        if getattr(self,"pm",None):
            self.image.setPixmap(self.pm.scaled(self.image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.scale()

class FilePainter(QStyledItemDelegate):
    def paint(self,p,option,item):
        source=item.data(Qt.UserRole)
        if source is None:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r=option.rect.adjusted(0,1,-1,-1)
        selected=bool(option.state & QStyle.State_Selected)
        p.setPen(QColor("#c9befb" if selected else "#e8eaf3"))
        p.setBrush(QColor("#f4f2ff" if selected else "#fafbfe" if option.state & QStyle.State_MouseOver else "#ffffff"))
        p.drawRoundedRect(r,8,8)
        x,y=r.left(),r.top()
        icon("grab","#adb4c6").paint(p,x+7,y+24,18,18)
        p.setPen(QColor(MUTE))
        p.drawText(QRect(x+27,y,31,r.height()),Qt.AlignCenter,str(item.row()+1))
        thumb=item.data(Qt.DecorationRole)
        if thumb:
            thumb.paint(p,x+65,y+7,49,53)
        else:
            icon("file").paint(p,x+73,y+19,26,26)
        text=source.path.name
        info=source.desc+"   ·   "+e.human(source.size)
        if source.password:
            info+="   ·   Unlocked"
        if source.subset:
            info+="   ·   Pages "+source.subset
        if source.crop:
            info+="   ·   Cropped"
        if source.turns:
            info+=f"   ·   {source.turns*90}°"
        f=QFont(p.font())
        for dy,s,bold in [(10,text,True),(34,info,False)]:
            f.setPixelSize(14 if bold else 13)
            f.setWeight(QFont.DemiBold if bold else QFont.Normal)
            p.setFont(f)
            p.setPen(QColor(INK if bold else MUTE))
            box=QRect(x+128,y+dy,max(40,r.width()-150),22)
            p.drawText(box,Qt.AlignVCenter|Qt.AlignLeft,p.fontMetrics().elidedText(s,Qt.ElideMiddle,box.width()))
        p.restore()
    def sizeHint(self,option,index):
        return QSize(100,70)

class Queue(QListWidget):
    external=pyqtSignal(list)
    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDragDropOverwriteMode(False)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setSpacing(2)
        self.setMinimumHeight(78)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Ignored)
    def startDrag(self,actions):
        # A drag carries a marker only. Never serialize source paths or credentials.
        if self.currentRow()<0 or self.count()<2:
            return
        data=QMimeData()
        data.setData("application/x-paperdock-position",b"move")
        drag=QDrag(self)
        drag.setMimeData(data)
        drag.setPixmap(icon("file",PURPLE,35).pixmap(35,35))
        self.startrow=self.currentRow()
        drag.exec_(Qt.MoveAction)
        self.setState(QAbstractItemView.NoState)
        drag.deleteLater()
    def dragEnterEvent(self,ev):
        if ev.mimeData().hasUrls() or ev.source() is self:
            ev.acceptProposedAction()
    def dragMoveEvent(self,ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()
        elif ev.source() is self:
            target=self.indexAt(ev.pos()).row()
            if target>=0:
                self.setCurrentRow(target)
            if ev.pos().y()<18 or ev.pos().y()>self.viewport().height()-18:
                bar=self.verticalScrollBar()
                bar.setValue(bar.value()+(-16 if ev.pos().y()<18 else 16))
            ev.acceptProposedAction()
    def dropEvent(self,ev):
        if ev.mimeData().hasUrls():
            self.external.emit([u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()])
            ev.acceptProposedAction()
            return
        if ev.source() is self and 0<=self.startrow<self.count():
            target=self.indexAt(ev.pos()).row()
            if target<0:
                target=self.count()-1
            if self.startrow!=target:
                self.insertItem(target,self.takeItem(self.startrow))
            self.setCurrentRow(target)
            ev.acceptProposedAction()

class Worker(QThread):
    progress=pyqtSignal(int,int,str)
    def __init__(self,tool,sources,opts):
        super().__init__()
        self.args=(tool,sources,opts)
        self.stop=threading.Event()
        self.paths=[]
        self.error=""
    def run(self):
        try:
            self.paths=e.run(*self.args,progress=self.progress.emit,stopped=self.stop.is_set)
        except e.Stopped:
            pass
        except Exception as err:
            self.error=problem(err)

class Working(QDialog):
    def __init__(self,parent,worker):
        super().__init__(parent)
        self.setWindowTitle("Paperdock")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint,False)
        self.setFixedWidth(460)
        v=layout(self,margin=24,space=17)
        v.addWidget(label("Processing on this computer","lead"))
        self.detail=label("Preparing files…","muted")
        self.bar=QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0,0)
        self.worker=worker
        self.cancel=btn("Cancel",self.reject)
        v.addWidget(self.detail)
        v.addWidget(self.bar)
        v.addWidget(self.cancel,0,Qt.AlignRight)
        worker.progress.connect(self.tick)
        worker.finished.connect(self.accept)
    def tick(self,n,total,msg):
        if not self.worker.stop.is_set():
            self.detail.setText(cropped(msg,self.detail,395))
            if total>1 or n==total:
                self.bar.setRange(0,total)
                self.bar.setValue(n)
    def reject(self):
        self.worker.stop.set()
        self.cancel.setDisabled(True)
        self.detail.setText("Stopping after the current step…")
    def closeEvent(self,ev):
        if self.worker.isRunning():
            self.reject()
            ev.ignore()
        else:
            ev.accept()


class Desk(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("main")
        self.setWindowTitle("Paperdock")
        self.setWindowIcon(QIcon(logo(96)))
        self.setAcceptDrops(True)
        self.setMinimumSize(900,620)
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1120,screen.width()-45),min(790,screen.height()-65))
        self.small=screen.height()<=800
        self.dest=Path.home()/"Paperdock"
        self.tool=""
        self.busy=False
        self.nav={}
        self.holder=None
        self.source=None
        self.dirty=False
        self.lastdir=""
        self.ready=False
        root=layout(self,True,space=0)
        rail=frame("rail")
        rail.setFixedWidth(219 if not self.small else 204)
        root.addWidget(rail)
        r=layout(rail,margin=(14,18 if self.small else 26,14,16),space=3)
        brand=layout(h=True,margin=(10,0,0,10 if self.small else 22),space=9)
        mark=label()
        mark.setPixmap(logo(36))
        brand.addWidget(mark)
        brand.addWidget(label("Paperdock","brand"),1)
        r.addLayout(brand)
        for key,(title,*_) in TOOLS.items():
            if key in ['join','scan','render']:
                cat=label({"join":"PDF TOOLS","scan":"SCANS & OCR","render":"CONVERT"}[key],"section")
                cat.setContentsMargins(12,9 if self.small else 15,0,5)
                r.addWidget(cat)
            b=btn("  "+title.replace("&","&&"),lambda _,k=key:self.switch(k),"nav",key)
            b.setIconSize(QSize(19,19))
            b.setCheckable(True)
            b.setFixedHeight(36 if self.small else 42)
            self.nav[key]=b
            r.addWidget(b)
        r.addStretch(1)
        r.addWidget(frame("rule"))
        secure=layout(h=True,margin=(9,12,0,4),space=9)
        secure.addWidget(glyph("shield","#13816c",21))
        status=layout(space=1)
        status.addWidget(label("Local processing","green"))
        status.addWidget(label("No document uploads","small"))
        secure.addLayout(status,1)
        r.addLayout(secure)

        center=layout(space=0)
        root.addLayout(center,1)
        self.gap=22 if self.small else 32
        body=layout(margin=(self.gap,17 if self.small else 27,self.gap,14 if self.small else 23),
                    space=13 if self.small else 20)
        center.addLayout(body,1)
        top=layout(h=True)
        words=layout(space=5)
        self.heading=label("","heading")
        self.intro=label("","muted",True)
        words.addWidget(self.heading)
        words.addWidget(self.intro)
        top.addLayout(words,1)
        top.addWidget(btn("Help",self.help,"plain","help"),0,Qt.AlignTop)
        body.addLayout(top)
        self.stack=QStackedWidget()
        self.stack.setMinimumHeight(190)
        self.stack.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Ignored)
        body.addWidget(self.stack,1)
        self.well=frame("well")
        self.stack.addWidget(self.well)
        v=layout(self.well,margin=8,space=7 if self.small else 10)
        v.addStretch(2)
        self.art=label()
        self.art.setPixmap(artwork(136 if self.small else 188))
        v.addWidget(self.art,0,Qt.AlignCenter)
        self.drop=label("","lead")
        v.addWidget(self.drop,0,Qt.AlignCenter)
        self.types=label("","meta")
        v.addWidget(self.types,0,Qt.AlignCenter)
        v.addSpacing(3 if self.small else 8)
        self.choose=btn("Choose files",self.browse,"primary","folderplus")
        v.addWidget(self.choose,0,Qt.AlignCenter)
        v.addStretch(2)
        queuebox=frame("pane")
        self.stack.addWidget(queuebox)
        column=layout(queuebox,margin=(14,10,14,10),space=6)
        heads=layout(h=True,space=6)
        self.count=label("","strong")
        heads.addWidget(self.count,1)
        self.clearbtn=btn("Clear",self.clear,"plain")
        self.addbtn=btn("Add files",self.browse,"","plus")
        heads.addWidget(self.clearbtn)
        heads.addWidget(self.addbtn)
        column.addLayout(heads)
        self.files=Queue()
        self.file_delegate=FilePainter(self.files)
        self.page_delegate=QStyledItemDelegate(self.files)
        self.files.external.connect(self.add)
        self.files.currentRowChanged.connect(self.selection)
        self.files.itemDoubleClicked.connect(self.view)
        self.files.model().rowsMoved.connect(self.moved)
        self.files.model().rowsInserted.connect(self.moved)
        column.addWidget(self.files,1)
        column.addWidget(frame("rule"))
        row=layout(h=True,space=4)
        self.previewbtn=btn("Preview",self.view,"plain","eye")
        self.rangesbtn=btn("Pages",self.subset,"plain","split")
        self.rotatebtn=btn("Rotate",self.rotate,"plain","rotate")
        self.cropbtn=btn("Crop",self.crop,"plain","crop")
        self.up=btn("",lambda:self.shift(-1),"mini","up","Move earlier  •  Alt+Up")
        self.down=btn("",lambda:self.shift(1),"mini","down","Move later  •  Alt+Down")
        self.delbtn=btn("Remove",self.remove,"plain","trash")
        self.draglabel=label("Drag to reorder","small")
        self.resetbtn=btn("Reset",self.reset_pages,"plain","reset")
        for w in [self.previewbtn,self.rangesbtn,self.rotatebtn,self.cropbtn,self.resetbtn]:
            row.addWidget(w)
        row.addStretch()
        row.addWidget(self.draglabel)
        for w in [self.up,self.down,self.delbtn]:
            row.addWidget(w)
        column.addLayout(row)
        self.config=frame("pane")
        body.addWidget(self.config)
        self.config_layout=layout(self.config,margin=(17,12,17,14) if self.small else (20,16,20,19),space=12)
        footer=frame("footer")
        center.addWidget(footer)
        foot=layout(footer,h=True,margin=(self.gap,12 if self.small else 17,self.gap,12 if self.small else 17),space=7)
        foot.addWidget(glyph("check","#13816c",17))
        self.safety=label("Original files stay unchanged","meta")
        foot.addWidget(self.safety,1)
        self.go=btn("Create PDF",self.run_task,"primary","arrow")
        self.go.setMinimumWidth(155)
        foot.addWidget(self.go)
        self.thumbs=QTimer(self)
        self.thumbs.setInterval(12)
        self.thumbs.timeout.connect(self.thumb)
        self.files.verticalScrollBar().valueChanged.connect(lambda:self.thumbs.start() if not self.busy else None)
        QShortcut(QKeySequence("Ctrl+O"),self,activated=self.browse)
        QShortcut(QKeySequence("Ctrl+Return"),self,activated=self.run_task)
        QShortcut(QKeySequence("Alt+Up"),self,activated=lambda:self.shift(-1))
        QShortcut(QKeySequence("Alt+Down"),self,activated=lambda:self.shift(1))
        delete=QShortcut(QKeySequence("Delete"),self.files,activated=self.remove)
        delete.setContext(Qt.WidgetShortcut)
        QShortcut(QKeySequence("F1"),self,activated=self.help)
        self.switch("join")

    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        QTimer.singleShot(0,self.adjust_labels)
    def adjust_labels(self):
        if not self.ready:
            return
        self.art.setVisible(self.stack.height()> (218 if self.small else 251))
        self.draglabel.setVisible(self.width()>=985 and self.files.count()>1)
        self.folder.setText(cropped(str(self.dest),self.folder,self.folder.width()-30))
        self.folder.setToolTip(str(self.dest))
    def highlight(self,hover):
        self.well.setProperty("hover",hover)
        self.well.style().unpolish(self.well)
        self.well.style().polish(self.well)
    def dragEnterEvent(self,ev):
        if not self.busy and ev.mimeData().hasUrls():
            ev.acceptProposedAction()
            self.highlight(True)
    def dragLeaveEvent(self,ev):
        self.highlight(False)
    def dropEvent(self,ev):
        self.highlight(False)
        if not self.busy:
            ev.acceptProposedAction()
            self.add([u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()])

    def switch(self,key):
        if self.busy:
            return
        if key==self.tool:
            self.nav[key].setChecked(True)
            return
        if self.tool and self.dirty and not ask(self,"Switch tools?","Switching clears the current selection and unsaved edits. Continue?"):
            self.nav[key].setChecked(False)
            return
        self.ready=False
        self.thumbs.stop()
        self.files.clear()
        self.source=None
        self.tool=key
        self.dirty=False
        for k,b in self.nav.items():
            b.setChecked(k==key)
            b.setIcon(icon(k,PURPLE if k==key else MUTE))
        _,heading,desc,name,action=TOOLS[key]
        self.heading.setText(heading)
        self.intro.setText(desc)
        self.go.setText(" "+action)
        one=key in e.SINGLE
        self.drop.setText("Drop a PDF here" if one else "Drop files here")
        self.choose.setText(" Choose a PDF" if one else " Choose files")
        supported=e.TYPES[key]
        self.types.setText("One PDF document" if one else "One or more PDF documents" if supported==e.PDF
            else ("PDF, " if supported==e.BOTH else "")+"JPG, PNG, TIFF, WebP, BMP and AVIF")
        self.addbtn.setText(" Replace PDF" if one else " Add files")
        grid=key=="pages"
        self.files.setViewMode(QListView.IconMode if grid else QListView.ListMode)
        self.files.setMovement(QListView.Snap if grid else QListView.Free)
        self.files.setWrapping(grid)
        self.files.setFlow(QListView.LeftToRight if grid else QListView.TopToBottom)
        self.files.setResizeMode(QListWidget.Adjust)
        self.files.setIconSize(QSize(115,142) if grid else QSize(46,52))
        self.files.setGridSize(QSize(137,181) if grid else QSize())
        self.files.setSpacing(3 if grid else 2)
        self.files.setItemDelegate(self.page_delegate if grid else self.file_delegate)
        self.files.setDragDropMode(QAbstractItemView.InternalMove)
        self.files.setDragDropOverwriteMode(False)
        self.files.setDefaultDropAction(Qt.MoveAction)
        self.resetbtn.setVisible(grid)
        if self.holder:
            self.config_layout.removeWidget(self.holder)
            self.holder.hide()
            self.holder.deleteLater()
        self.holder=QWidget()
        self.config_layout.addWidget(self.holder)
        self.options=layout(self.holder,space=9 if self.small else 13)
        self.fields={}
        self.groups={}
        def addrow():
            self.row=layout(h=True,space=13)
            self.options.addLayout(self.row)
        def field(id,title,widget,grow=1):
            box=QWidget()
            col=layout(box,space=5)
            hint=label(title,"caption")
            hint.setBuddy(widget)
            col.addWidget(hint)
            col.addWidget(widget)
            self.row.addWidget(box,grow)
            self.fields[id]=widget
            self.groups[id]=(box,hint)
            widget.setAccessibleName(title)
            if isinstance(widget,Choice):
                widget.currentIndexChanged.connect(self.settings)
            return widget
        def choice(k,t,vals,i=0,grow=1):
            return field(k,t,Choice(vals,i),grow)
        paper=["Fit image size","A4 · auto orientation","Letter · auto orientation"]
        if key not in {"join","pages"}:
            addrow()
        if key=="split":
            choice("mode","Split method",["Every N pages","Extract into one PDF","One PDF per range"],0,4)
            count=field("n","Pages per PDF",QSpinBox(),3)
            count.setRange(1,e.MAX_PAGES)
            rg=field("ranges","Pages or ranges",QLineEdit(),5)
            rg.setPlaceholderText("1-3, 5, 8-10")
        elif key=="shrink":
            choice("mode","Compression",["Lossless · keep full image quality","Balanced · 160 dpi","Smaller file · 100 dpi"],1,4)
        elif key=="lock":
            choice("mode","Password protection",["Set a password","Save unlocked copy"],0,4)
            for k,t in [("key","New password"),("confirm","Confirm password")]:
                w=field(k,t,QLineEdit(),4)
                w.setEchoMode(QLineEdit.Password)
                w.setMaxLength(40)
        elif key=="scan":
            choice("effect","Enhancement",["Original","Enhanced color","Grayscale","Black & white"],1,4)
            choice("fmt","Save as",["PDF","PNG","JPG"],0,2)
            choice("paper","Page size",paper,1,4)
        elif key=="ocr":
            choice("mode","Output",["Searchable PDF · OCR","Plain text · OCR","Existing PDF text"],0,5)
            langs=e.languages()
            self.langs=langs
            choice("lang","OCR language",[{"eng":"English","fin":"Finnish","fas":"Persian","swe":"Swedish"}.get(l,l) for l in langs] or ["No data"],0,3)
            choice("dpi","Resolution",["150 dpi","200 dpi","300 dpi"],1,3)
        elif key in ("render","convert"):
            choice("fmt","Image format",list(e.FORMATS),1 if key=="render" else 0,3)
            if key=="render":
                choice("dpi","Resolution",["96 dpi","150 dpi","200 dpi","300 dpi","400 dpi"],2,4)
            else:
                choice("limit","Longest side",["Original size","4096 px","2560 px","1920 px","1280 px","800 px"],0,4)
            choice("quality","Quality",["100%","95%","90%","80%","70%","60%"],2,3)
        addrow()
        self.name=field("name","File name",QLineEdit(name),4)
        if key=="join":
            choice("paper","Photo page size",paper,1,4)
        destbox=QWidget()
        destrow=layout(destbox,True,space=5)
        self.folder=QLineEdit()
        self.folder.setReadOnly(True)
        self.folder.setMinimumWidth(85)
        self.folder.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        destrow.addWidget(self.folder,1)
        destrow.addWidget(btn("",self.change_dest,"","folder","Choose output folder",PURPLE))
        field("folder","Save to",destbox,6)
        self.tip=label("","meta",True)
        self.options.addWidget(self.tip)
        self.ready=True
        self.settings()
        self.refresh()

    def index(self,k):
        return self.fields[k].currentIndex() if k in self.fields else 0
    def fmt(self):
        if self.tool=="ocr":
            return "PDF" if not self.index("mode") else "TXT"
        return self.fields["fmt"].currentText() if "fmt" in self.fields else "PDF"
    def settings(self):
        if not self.ready:
            return
        key=self.tool
        mode=self.index("mode")
        tip=""
        if key=="split":
            self.groups["n"][0].setVisible(mode==0)
            self.groups["ranges"][0].setVisible(mode!=0)
            tip=["Use 1 for a separate PDF per page.","List the pages in the order you want, for example 4, 1-3.","Each comma-separated group becomes a PDF. For example, 1-3, 4-6."][mode]
            self.go.setText(" Extract pages" if mode==1 else " Split PDF")
        elif key=="lock":
            for k in ["key","confirm"]:
                self.groups[k][0].setVisible(mode==0)
            if self.name.text() in ["Protected","Unlocked"]:
                self.name.setText("Unlocked" if mode else "Protected")
            tip="Enter the original password when adding the PDF. This copy will have no password." if mode else "AES-256 encryption. Keep the password safe. Paperdock cannot recover it."
        elif key in ("render","convert"):
            self.fields["quality"].setEnabled(self.fmt() in {"JPG","WebP"})
        elif key=="scan":
            self.fields["paper"].setEnabled(self.fmt()=="PDF")
            if self.files.count():
                for j in range(self.files.count()):
                    self.files.item(j).setIcon(QIcon())
                self.thumbs.start()
        elif key=="ocr":
            for k in ["lang","dpi"]:
                self.fields[k].setEnabled(mode!=2)
            tip=["OCR rebuilds each page as an image with searchable text. Review the result for errors.",
                 "OCR may misread numbers and handwriting. Check the exported text.",
                 "Copies selectable text from PDFs. Use OCR for photographed or scanned pages."][mode]
        elif key=="shrink":
            tip="If compression would increase the file size, an unprotected original is copied unchanged."
        self.tip.setText(tip)
        self.tip.setVisible(bool(tip))
        self.groups["name"][1].setText("File name  ·  ."+self.fmt().lower())
        QTimer.singleShot(0,self.adjust_labels)



    def change_dest(self):
        path=QFileDialog.getExistingDirectory(self,"Choose a local output folder",str(self.dest if self.dest.exists() else self.dest.parent))
        if path:
            try:
                self.dest=e.local(path)
                self.adjust_labels()
            except Exception as err:
                show_error(self,problem(err))
    def browse(self):
        if self.busy:
            return
        filters="Supported files ("+" ".join("*"+ext for ext in sorted(e.TYPES[self.tool]))+")"
        if self.tool in e.SINGLE:
            path,_=QFileDialog.getOpenFileName(self,"Choose a PDF",self.lastdir,filters)
            files=[path] if path else []
        else:
            files,_=QFileDialog.getOpenFileNames(self,"Choose files",self.lastdir,filters)
        if files:
            self.lastdir=str(Path(files[0]).parent)
            self.add(files)
    def add(self,paths):
        if self.busy or not paths:
            return
        one=self.tool in e.SINGLE
        if one and len(paths)>1:
            show_error(self,"Choose one PDF at a time for this tool.")
            return
        if one and self.dirty and not ask(self,"Replace PDF?","Replace the current PDF and clear your edits?"):
            return
        errors=[]
        first=self.files.count()
        for path in paths:
            path=Path(path)
            if path.suffix.lower() not in e.TYPES[self.tool]:
                errors.append(f"{path.name} — unsupported format.")
                continue
            try:
                pw=""
                src=None
                while True:
                    try:
                        src=e.inspect(path,pw)
                        break
                    except e.PasswordRequired:
                        prompt="Incorrect password. Try again." if pw else "Enter the PDF opening password."
                        pw,ok=QInputDialog.getText(self,"Protected PDF",prompt+"\n"+cropped(path.name,self,330),QLineEdit.Password)
                        if not ok:
                            break
                if not src:
                    continue
                if one:
                    self.files.clear()
                    self.source=src
                    self.dirty=False
                    first=0
                    if self.tool=="lock":
                        self.fields["key"].clear()
                        self.fields["confirm"].clear()
                if self.tool=="pages":
                    self.reset_pages()
                else:
                    item=QListWidgetItem()
                    item.setData(Qt.UserRole,src)
                    item.setText(src.path.name)
                    item.setToolTip(str(src.path))
                    self.files.addItem(item)
            except Exception as err:
                errors.append(path.name+" — "+problem(err))
        if first<self.files.count():
            self.files.setCurrentRow(first)
        self.refresh()
        if errors:
            msg="\n".join(errors[:5])
            if len(errors)>5:
                msg+=f"\nPlus {len(errors)-5} more."
            show_error(self,msg,"Files that could not be added")

    def refresh(self):
        if not self.ready:
            return
        n=self.files.count()
        self.stack.setCurrentIndex(int(bool(n)))
        self.go.setEnabled(bool(n))
        if self.tool=="pages":
            self.count.setText(f"{n} page"+("s" if n!=1 else "")+"   ·   "+cropped(self.source.path.name,self.count,255) if self.source else "")
        else:
            pages=sum(len(s.indices()) for s in self.sources())
            self.count.setText(f"{n} file"+("s" if n!=1 else "")+"   ·   "+str(pages)+" page"+("s" if pages!=1 else ""))
        self.selection()
        QTimer.singleShot(0,self.adjust_labels)
        if n and not self.busy:
            self.thumbs.start()
        else:
            self.thumbs.stop()
    def moved(self,*a):
        if self.ready:
            QTimer.singleShot(0,self.selection)
    def selected(self):
        item=self.files.currentItem()
        if not item:
            return None
        return self.source if self.tool=="pages" else item.data(Qt.UserRole)
    def sources(self):
        if self.tool=="pages":
            return [self.source] if self.source else []
        return [self.files.item(n).data(Qt.UserRole) for n in range(self.files.count())]
    def selection(self,*a):
        if not self.ready:
            return
        n,i=self.files.count(),self.files.currentRow()
        src=self.selected()
        grid=self.tool=="pages"
        photo=bool(src and not src.ispdf)
        self.rangesbtn.setVisible(bool(src and src.count>1 and self.tool in {"join","render","scan","convert","ocr"}))
        self.cropbtn.setVisible(photo and src.count==1)
        self.rotatebtn.setVisible(grid or photo)
        self.up.setEnabled(i>0)
        self.down.setEnabled(i>=0 and i<n-1)
        self.delbtn.setEnabled(i>=0 and (not grid or n>1))
        self.previewbtn.setEnabled(i>=0)
        self.draglabel.setVisible(self.width()>=985 and n>1)
        if grid and self.source:
            self.dirty=n!=self.source.count or any(
                self.files.item(j).data(Qt.UserRole)!=(j,0) for j in range(n))
        elif n:
            self.dirty=True
    def thumb(self):
        if self.busy or self.files.count()==0:
            self.thumbs.stop()
            return
        top=self.files.indexAt(QPoint(9,8)).row()
        if top<0:
            top=self.files.indexAt(QPoint(56,52)).row()
        top=max(0,top-5)
        for i in range(top,min(top+80,self.files.count())):
            item=self.files.item(i)
            if item.icon().isNull():
                try:
                    src=self.source if self.tool=="pages" else item.data(Qt.UserRole)
                    if self.tool=="pages":
                        idx,rot=item.data(Qt.UserRole)
                    else:
                        idx,rot=src.indices()[0],0
                    pm=pix(e.preview(src,idx,280 if self.tool=="pages" else 115,effect=self.index("effect")))
                    if rot:
                        pm=pm.transformed(QTransform().rotate(90*rot),Qt.SmoothTransformation)
                    item.setIcon(QIcon(pm))
                except Exception:
                    item.setIcon(icon("file"))
                return
        self.thumbs.stop()
    def clear(self):
        if self.busy:
            return
        if self.dirty and self.files.count()>1 and not ask(self,"Clear selection?","Remove all items and their edits from this list? Original files stay unchanged."):
            return
        self.files.clear()
        self.source=None
        self.dirty=False
        for key in ["key","confirm"]:
            if key in self.fields:
                self.fields[key].clear()
        self.refresh()
    def reset_pages(self):
        if not self.source:
            return
        self.ready=False
        self.files.clear()
        for i in range(self.source.count):
            it=QListWidgetItem(f"Page {i+1}")
            it.setData(Qt.UserRole,(i,0))
            it.setTextAlignment(Qt.AlignCenter)
            it.setSizeHint(QSize(130,174))
            self.files.addItem(it)
        self.files.setCurrentRow(0)
        self.ready=True
        self.refresh()
    def shift(self,direction):
        i=self.files.currentRow()
        j=i+direction
        if self.busy or i<0 or j<0 or j>=self.files.count():
            return
        self.files.insertItem(j,self.files.takeItem(i))
        self.files.setCurrentRow(j)
        self.refresh()
    def remove(self):
        i=self.files.currentRow()
        if i<0 or self.busy or not self.delbtn.isEnabled():
            return
        self.files.takeItem(i)
        if not self.files.count():
            self.source=None
            self.dirty=False
        self.refresh()
    def rotate(self):
        it=self.files.currentItem()
        if not it:
            return
        if self.tool=="pages":
            idx,r=it.data(Qt.UserRole)
            it.setData(Qt.UserRole,(idx,(r+1)%4))
        else:
            src=self.selected()
            src.turns=(src.turns+1)%4
            it.setData(Qt.UserRole,src)
        it.setIcon(QIcon())
        self.refresh()
    def subset(self):
        src=self.selected()
        if not src:
            return
        text=src.subset
        while True:
            text,ok=QInputDialog.getText(self,"Choose pages",f"Source has {src.count} pages. Blank selects all.\nEnter pages in order, for example 3, 1-2.",text=text)
            if not ok:
                return
            try:
                e.parse_range(text,src.count)
                src.subset=text.strip()
                self.files.currentItem().setIcon(QIcon())
                self.refresh()
                return
            except e.Problem as err:
                show_error(self,str(err))
    def crop(self):
        src=self.selected()
        if not src:
            return
        dlg=QDialog(self)
        dlg.setWindowTitle("Crop photo")
        dlg.resize(750,min(740,QApplication.primaryScreen().availableGeometry().height()-110))
        v=layout(dlg,margin=18,space=14)
        v.addWidget(label("Drag a rectangle to keep part of the original photo. Rotation follows cropping.","muted",True))
        try:
            view=CropView(src)
        except Exception as err:
            show_error(self,problem(err))
            return
        v.addWidget(view,1)
        row=layout(h=True)
        row.addWidget(btn("Reset",view.reset,"plain","reset"))
        row.addStretch()
        row.addWidget(btn("Cancel",dlg.reject))
        row.addWidget(btn("Apply crop",dlg.accept,"primary"))
        v.addLayout(row)
        if dlg.exec_():
            src.crop=view.selection
            self.files.currentItem().setIcon(QIcon())
            self.refresh()
        dlg.deleteLater()
    def view(self,*args):
        src=self.selected()
        if not src or self.busy:
            return
        fixed=self.tool=="pages"
        idx,rot=self.files.currentItem().data(Qt.UserRole) if fixed else (src.indices()[0],0)
        dlg=Viewer(self,src,idx,rot,self.index("effect"),fixed)
        dlg.exec_()
        dlg.deleteLater()
    def options_dict(self):
        ext=self.fmt()
        name=self.name.text().strip()
        if name.lower().endswith("."+ext.lower()):
            name=name[:-len(ext)-1]
        opts=dict(name=e.filelabel(name),dest=self.dest,fmt=ext)
        for k,w in self.fields.items():
            if k in ["name","folder","fmt"]:
                continue
            if k=="lang":
                opts[k]=self.langs[self.index(k)] if self.langs else ""
            elif k in ["quality","dpi","limit"]:
                opts[k]=int(''.join(i for i in w.currentText() if i.isdigit()) or "0")
            elif isinstance(w,Choice):
                opts[k]=w.currentIndex()
            elif isinstance(w,QLineEdit):
                opts[k]=w.text()
            elif isinstance(w,QSpinBox):
                opts[k]=w.value()
        if self.tool=="pages":
            opts["layout"]=[self.files.item(i).data(Qt.UserRole) for i in range(self.files.count())]
        return opts

    def run_task(self):
        if self.busy or self.files.count()==0:
            return
        try:
            opts=self.options_dict()
            sources=self.sources()
            if self.tool=="split":
                n=len(e.split_groups(sources[0].count,opts["mode"],opts["ranges"],opts["n"]))
            elif self.tool in ["convert","render"] or (self.tool=="scan" and self.fmt()!="PDF"):
                n=sum(len(s.indices()) for s in sources)
            else:
                n=1
            if n>100 and not ask(self,"Large export",f"This will create {n:,} files in the output folder. Continue?"):
                return
            if any(s.password for s in sources) and not (self.tool=="lock" and opts["mode"]==0):
                if not ask(self,"Unprotected output","This creates a copy without PDF password protection. Save to a private folder. Continue?"):
                    return
            if self.tool=="lock" and opts["mode"]==0 and len(opts["key"])<8 and opts["key"]:
                if not ask(self,"Short password","This password is short and easier to guess. Continue with it?"):
                    return
        except Exception as err:
            show_error(self,problem(err))
            return
        self.busy=True
        self.thumbs.stop()
        try:
            worker=Worker(self.tool,sources,opts)
            dialog=Working(self,worker)
            worker.start()
            dialog.exec_()
            worker.wait()
            dialog.deleteLater()
            if worker.error:
                show_error(self,worker.error,"Could not finish")
            elif worker.paths:
                self.dirty=False
                for k in ["key","confirm"]:
                    if k in self.fields:
                        self.fields[k].clear()
                self.success(worker.paths,sources)
        finally:
            self.busy=False
            self.thumbs.start()

    def success(self,paths,sources):
        dlg=QDialog(self)
        dlg.setWindowTitle("Paperdock")
        dlg.setFixedWidth(500)
        v=layout(dlg,margin=24,space=12)
        top=layout(h=True)
        top.addWidget(glyph("check","#128069",25))
        top.addWidget(label("File saved" if len(paths)==1 else f"{len(paths)} files saved","lead"),1)
        v.addLayout(top)
        content=frame("pane")
        info=layout(content,margin=15,space=6)
        total=sum(p.stat().st_size for p in paths if p.exists())
        desc=e.human(total)
        if self.tool=="shrink":
            before=sum(s.size for s in sources)
            desc=f"{e.human(before)}  →  {desc}   ·   "+(f"{1-total/before:.1%} smaller" if total<before else "No size reduction")
        info.addWidget(label(paths[0].name if len(paths)==1 else f"{paths[0].name} and {len(paths)-1} more","strong",True))
        info.addWidget(label(desc,"meta"))
        location=label(str(paths[0].parent),"muted",True)
        location.setTextInteractionFlags(Qt.TextSelectableByMouse)
        info.addWidget(location)
        v.addWidget(content)
        row=layout(h=True)
        row.addWidget(btn("Open folder",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths[0].parent))),"","folder"))
        row.addStretch()
        row.addWidget(btn("Done",dlg.accept,"primary"))
        v.addLayout(row)
        dlg.exec_()
        dlg.deleteLater()

    def help(self):
        dlg=QDialog(self)
        dlg.setWindowTitle("Help & privacy")
        dlg.setFixedWidth(546)
        v=layout(dlg,margin=24,space=11)
        v.addWidget(label("Paperdock 1.0","lead"))
        for title,desc in [
            ("Add and arrange","Drop files or press Ctrl+O. Double-click to preview. Drag to reorder, or select an item and press Alt+Up or Alt+Down. Use Delete to remove a selected item."),
            ("Choose pages","For a multi-page PDF, use Pages to include a range such as 1, 3-5. Organize pages shows original page numbers. Reset restores the original order."),
            ("Save copies","Choose a folder beside Save to. Ctrl+Enter starts the job. Existing names get a number. Check your copy before sharing. PDF edits can affect signatures, forms, bookmarks and links."),
            ("Keep documents private","Paperdock does not upload documents or keep a recent-file list. Choose a folder outside cloud sync. Files in a synced folder can still be uploaded by other apps. Outputs are unencrypted unless you set a password in Protect PDF."),
            ("Scans and text","Use Clean up scans for photos. OCR works best on straight, clear pages. Verify the recognized text before relying on it.")]:
            v.addWidget(label(title,"strong"))
            v.addWidget(label(desc,"muted",True))
        v.addWidget(btn("Close",dlg.accept,"primary"),0,Qt.AlignRight)
        dlg.exec_()
        dlg.deleteLater()

    def closeEvent(self,ev):
        if self.busy:
            ev.ignore()
        else:
            self.thumbs.stop()
            ev.accept()

def application():
    if sys.platform=="win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Paperdock.Desktop.1")
        except Exception:
            pass
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling,True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps,True)
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app=QApplication([sys.argv[0]])
    app.setApplicationName("Paperdock")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(logo(96)))
    app.setStyleSheet(STYLE)
    return app

if __name__=="__main__":
    app=application()
    window=Desk()
    if sys.argv[1:]==["--self-test"]:
        import tempfile
        from PIL import features
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            with e.pdf.open() as doc:
                page=doc.new_page(width=400,height=180)
                page.insert_text((30,70),"Document 1234",fontsize=28)
                page.get_pixmap(dpi=200).save(root/"Scan.png")
                doc.save(root/"Note.pdf")
            window.setAttribute(Qt.WA_DontShowOnScreen,True)
            window.dest=root
            window.show()
            app.processEvents()
            sample=e.inspect(root/"Scan.png")
            opts=dict(dest=root,name="Demo",lang="eng",dpi=200)
            result=e.run("ocr",[sample],opts)[0]
            with e.pdf.open(result) as book:
                if "1234" not in book[0].get_text():
                    sys.exit(2)
            window.add([root/"Scan.png",root/"Note.pdf"])
            window.thumb()
            if window.files.count()!=2 or window.files.item(0).icon().isNull():
                sys.exit(3)
            job=Worker("join",window.sources(),window.options_dict())
            window.thumbs.stop()
            job.start()
            job.wait()
            if job.error or not job.paths or e.inspect(job.paths[0]).count!=2:
                sys.exit(4)
            for ft in ["webp","jpg","libtiff","avif"]:
                if not features.check(ft):
                    sys.exit(5)
            window.close()
        sys.exit(0)
    window.show()
    argv=[x for x in sys.argv[1:] if not x.startswith("-")]
    if argv:
        QTimer.singleShot(0,lambda:window.add(argv))
    sys.exit(app.exec_())
