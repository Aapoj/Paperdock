"""Vector artwork and interface palette for Paperdock."""
from PyQt5.QtCore import Qt, QSize, QByteArray
from PyQt5.QtGui import QPixmap, QPainter, QIcon
from PyQt5.QtSvg import QSvgRenderer

PURPLE="#5745DA"
INK="#202439"
MUTE="#626B81"
PATH={
 "join":"M3 4h7v10H3z M14 10h7v10h-7z M14 4h5v3 M5 17v3h5",
 "pages":"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 "split":"M4 8V5q0-2 2-2h12q2 0 2 2v3 M4 16v3q0 2 2 2h12q2 0 2-2v-3 M2 12h3 M8.5 12h2 M14 12h2 M19 12h3",
 "shrink":"M3 3l7 7 M4 10h6V4 M21 21l-7-7 M14 20v-6h6 M3 16v5h5 M16 3h5v5",
 "lock":"M6 10h12q2 0 2 2v8q0 1-2 1H6q-2 0-2-2v-7q0-2 2-2z M7 10V7a5 5 0 0 1 10 0v3 M12 14v3",
 "scan":"M3 8V5q0-2 2-2h3 M16 3h3q2 0 2 2v3 M3 16v3q0 2 2 2h3 M16 21h3q2 0 2-2v-3 M2 12h20 M7 9V7h10v2 M7 15v2h10v-2",
 "convert":"M3 8c3-7 14-7 18 0 M21 3v5h-5 M21 16c-3 7-14 7-18 0 M3 21v-5h5",
 "render":"M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2z M3 17l5-5 3 3 5-6 5 6 M8 8h.4v.4H8z",
 "ocr":"M3 8V5q0-2 2-2h3 M16 3h3q2 0 2 2v3 M3 16v3q0 2 2 2h3 M16 21h3q2 0 2-2v-3 M7 9V7h10v2 M12 7v10 M10 17h4",
 "folder":"M2 7V5q0-1 2-1h5l2 3h9q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z M2 10h20",
 "folderplus":"M2 7V5q0-1 2-1h5l2 3h9q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z M12 10v7 M8.5 13.5h7",
 "shield":"M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M8 12l3 3 5-6",
 "help":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 5 2q-2 1-2 3 M12 17v.1",
 "arrow":"M4 12h16 M14 6l6 6-6 6",
 "plus":"M12 4v16 M4 12h16", "x":"M6 6l12 12 M6 18L18 6",
 "up":"M5 15l7-7 7 7", "down":"M5 9l7 7 7-7",
 "left":"M15 5l-7 7 7 7","right":"M9 5l7 7-7 7",
 "rotate":"M21 5v6h-6 M21 11a9 9 0 1 0-2 7",
 "crop":"M6 2v16h16 M2 6h16v16",
 "trash":"M3 6h18 M9 6V3h6v3 M5 6l1 15h12l1-15 M10 10v7 M14 10v7",
 "eye":"M1.5 12Q12-4 22.5 12 12 28 1.5 12z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
 "check":"M4 13l5 5L20 6", "reset":"M3 5v6h6 M3 11a9 9 0 1 1 2 7",
 "file":"M5 3h9l5 5v13H5z M14 3v6h5 M8 13h8 M8 17h6",
 "grab":"M9 6v.4 M9 12v.4 M9 18v.4 M15 6v.4 M15 12v.4 M15 18v.4",
 "computer":"M3 3h18v13H3z M12 16v5 M7 21h10",
 "info":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 11v6 M12 7v.1",
}

def draw(svg,w,h):
    pm = QPixmap(w*2,h*2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(2)
    return pm

def icon(name,color=MUTE,size=20):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATH[name]}" fill="none" stroke="{color}" stroke-width="{2.9 if name=="grab" else 1.8}" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return QIcon(draw(svg,size,size))

def logo(size=40):
    return draw('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
    <defs><linearGradient id="l" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#8468ff"/><stop offset="1" stop-color="#4635ce"/></linearGradient></defs>
    <rect x="1" y="1" width="46" height="46" rx="13" fill="url(#l)"/>
    <path d="M11 27l13 7 13-7v5l-13 7-13-7z" fill="#bcb0ff"/>
    <path d="M10 22l14 7 14-7v4l-14 7-14-7z" fill="#ded8ff"/>
    <path d="M8 17.5L24 9l16 8.5L24 26z" fill="#fff"/></svg>''',size,size)

def artwork(size=192):
    return draw('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 212 120">
    <defs>
      <linearGradient id="purple" x1="0" y1="0" x2="0.8" y2="1"><stop stop-color="#9985ff"/><stop offset="1" stop-color="#5846e1"/></linearGradient>
      <linearGradient id="paper" x1="0" y1="0" x2="0.7" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#f2f1ff"/></linearGradient>
    </defs>
    <ellipse cx="106" cy="106" rx="66" ry="7" fill="#eeecfe"/>
    <g stroke-linecap="round" fill="none">
      <path d="M24 49h10 M29 44v10 M168 19h8 M172 15v8 M183 82h7 M186.5 78.5v7" stroke="#ad9df6" stroke-width="2.8"/>
      <circle cx="45" cy="77" r="3" stroke="#8bd3c9" stroke-width="2.6"/>
      <circle cx="137" cy="10" r="2" stroke="#8bd3c9" stroke-width="1.8"/>
    </g>
    <g transform="rotate(-16 86 65)">
      <rect x="55" y="26" width="56" height="73" rx="7" fill="#b4a9fb"/>
      <rect x="55" y="23" width="56" height="73" rx="7" fill="#e1dcff" stroke="#ad9bf9" stroke-width="1.4"/>
      <rect x="62" y="31" width="42" height="30" rx="3" fill="#afa2fe"/>
      <circle cx="72" cy="40" r="4" fill="#fff"/>
      <path d="M62 58l12-11 7 6 10-13 13 14v7H62z" fill="#7561e3"/>
      <path d="M64 70h31 M64 78h22" stroke="#b09bff" stroke-width="3" stroke-linecap="round"/>
    </g>
    <g transform="rotate(15 135 66)">
      <rect x="111" y="31" width="51" height="65" rx="7" fill="#99dfd7"/>
      <rect x="111" y="28" width="51" height="65" rx="7" fill="#ddf8f3" stroke="#83cec6" stroke-width="1.6"/>
      <path d="M121 41h31 M121 49h31 M121 57h22" stroke="#7dc4bb" stroke-width="3.3" stroke-linecap="round"/>
    </g>
    <rect x="80" y="19" width="61" height="85" rx="8" fill="#6351dd" opacity=".22"/>
    <path d="M87 14h34l18 18v59q0 8-8 8H87q-8 0-8-8V22q0-8 8-8z" fill="url(#paper)" stroke="#9480f3" stroke-width="1.7"/>
    <path d="M120 14v12q0 7 7 7h12" fill="#d0c6ff" stroke="#9480f3" stroke-width="1.7"/>
    <path d="M91 39h20 M91 49h35 M91 59h35 M91 69h20" stroke="#baaff8" stroke-linecap="round" stroke-width="4"/>
    <circle cx="135" cy="87" r="21" fill="url(#purple)" stroke="#fff" stroke-width="3"/>
    <path d="M135 79v16 M127 87h16" stroke="#fff" stroke-width="3.5" stroke-linecap="round"/>
    </svg>''',size,round(size*120/212))

STYLE="""
QWidget {font-family:"Segoe UI";font-size:14px;color:#23273d;}
QWidget#main, QDialog {background:#f6f7fb;}
QFrame#rail,QFrame#pane,QFrame#footer {background:#ffffff;}
QFrame#rail {border-right:1px solid #e4e6f0;}
QFrame#footer {border-top:1px solid #e2e5ef;}
QFrame#pane {border:1px solid #e1e4ee;border-radius:14px;}
QFrame#well {background:#fbfbff;border:2px dashed #c7c4e7;border-radius:16px;}
QFrame#well[hover="true"] {background:#f0edff;border-color:#7360ed;}
QFrame#rule {background:#e5e8f0;max-height:1px; min-height:1px;}
QLabel {background:transparent;border:none;}
QLabel#brand {font-size:21px;font-weight:600;letter-spacing:-0.6px;color:#21233d;}
QLabel#heading {font-size:28px;font-weight:600;letter-spacing:-0.65px;color:#1b2036;}
QLabel#lead {font-size:19px;font-weight:600;letter-spacing:-0.3px;}
QLabel#section {font-size:11px;font-weight:700;color:#7a8097;letter-spacing:1.35px;}
QLabel#meta {font-size:13px;color:#697187;}
QLabel#muted {font-size:14px;color:#636b80;}
QLabel#caption {font-size:13px;font-weight:600;color:#464d63;}
QLabel#strong {font-size:15px;font-weight:600;}
QLabel#small {font-size:12px;color:#70798f;}
QLabel#note {font-size:13px;color:#5345b6;}
QLabel#green {font-size:13px;color:#167664;font-weight:600;}
QPushButton {background:white;border:1px solid #dce0eb; padding:0 13px;border-radius:8px;
 min-height:35px;font-weight:600;font-size:13px;color:#424a62;}
QPushButton:hover {background:#f3f2ff;color:#4f40cf;border-color:#cbc5f3;}
QPushButton:pressed {background:#e4e1fc;}
QPushButton:disabled {background:#f4f4f8;color:#9da3b4;border-color:#e9e9ee;}
QPushButton#nav {font-size:14px;font-weight:500; text-align:left;padding:0 12px;
 border:0;background:transparent;color:#4c546c;border-radius:9px;min-height:36px;}
QPushButton#nav:hover {background:#f4f5fa;}
QPushButton#nav:checked {background:#eeebff;color:#513ccc;font-weight:600;}
QPushButton#primary {font-size:14px;font-weight:600;background:#5946dd;color:white;
 border:1px solid #503bd6;min-height:40px;padding:0 20px;border-radius:9px;}
QPushButton#primary:hover {background:#4834cd;}
QPushButton#primary:pressed {background:#3827b5;}
QPushButton#primary:disabled {background:#dcdaf4;border-color:#dcdaf4;color:#79769e;}
QPushButton#plain, QPushButton#mini, QPushButton#link {background:transparent;color:#5e667f;border-color:transparent;padding:0 8px;min-height:30px;}
QPushButton#link {color:#5946d8;}
QPushButton#mini {padding:0 5px;}
QPushButton#plain:hover,QPushButton#mini:hover,QPushButton#link:hover {background:#edebff;color:#4b37cc;}
QPushButton#mini:disabled,QPushButton#plain:disabled {color:#a5a9b5;}
QPushButton:focus {border:1px solid #9a8bff;}
QLineEdit,QComboBox,QSpinBox {font-size:14px;min-height:35px;background:white;border:1px solid #d9deeb;border-radius:8px;padding:0 10px; selection-background-color:#6253de;}
QComboBox {padding-right:7px;}
QLineEdit:focus,QComboBox:focus,QSpinBox:focus {border:1px solid #7d68f1;}
QLineEdit:disabled,QComboBox:disabled,QSpinBox:disabled {background:#f3f4f8;color:#969db0;}
QComboBox::drop-down {width:23px;border:none;}
QComboBox QAbstractItemView {background:#fff;selection-color:#4d3bc7;selection-background-color:#efedff;border:1px solid #dcdfed;padding:4px;outline:none;}
QListWidget {background:transparent;border:none;outline:0;selection-background-color:#efedff;selection-color:#282245;}
QListWidget::item {border-radius:8px;border:1px solid transparent;}
QListWidget::item:selected {background:#efedff;border-color:#c5bafa;}
QListWidget::item:hover:!selected {background:#f5f6fb;}
QScrollBar:vertical {width:10px;background:transparent;}
QScrollBar::handle:vertical {background:#d0d4e5;min-height:30px;border-radius:5px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QToolTip {color:white;background:#323750;border:0;padding:5px;}
QProgressBar {background:#eceefa;border:none;border-radius:4px;max-height:8px;min-height:8px;}
QProgressBar::chunk {background:#604be4;border-radius:4px;}
"""
