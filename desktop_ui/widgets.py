"""Small, accessible Qt widgets shared by the application pages."""
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateEdit,
    QDialog, QDialogButtonBox, QFormLayout, QFrame, QHeaderView, QLabel, QLineEdit,
    QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout)

STYLE = """
QWidget { background:#0c1512; color:#f2f6ee; font-family:'Segoe UI'; font-size:14px; }
QMainWindow, QDialog { background:#0c1512; }
QFrame#sidebar { background:#101e17; border-right:1px solid #33463b; }
QFrame#card { background:#18251f; border:1px solid #33463b; border-radius:12px; }
QFrame#card QLabel { background:transparent; }
QLabel#title { font-size:27px; font-weight:700; }
QLabel#brand { font-size:28px; font-weight:700; color:#d6ff42; }
QLabel#muted { color:#a4b7a9; }
QLabel#notice { color:#ffcc78; padding:8px; }
QLabel#metric { font-size:32px; font-weight:700; color:#d6ff42; }
QPushButton { background:#233629; border:1px solid #3d5143; border-radius:7px; padding:9px 15px; }
QPushButton:hover { background:#304a38; }
QPushButton:disabled { color:#6f8277; background:#152219; }
QPushButton#primary { background:#d6ff42; color:#102014; font-weight:700; border-color:#d6ff42; }
QPushButton#primary:hover { background:#e4ff84; }
QPushButton#danger { color:#ffb7ac; border-color:#915c53; }
QPushButton#nav { text-align:left; padding:13px 15px; border:0; background:transparent; }
QPushButton#nav:checked { background:#d6ff42; color:#102014; font-weight:700; }
QLineEdit, QSpinBox, QDateEdit, QComboBox, QTextEdit, QPlainTextEdit, QTextBrowser {
 background:#111e17; border:1px solid #405448; border-radius:6px; padding:8px; selection-background-color:#d6ff42; selection-color:#102014; }
QLineEdit:focus, QPlainTextEdit:focus { border-color:#d6ff42; }
QComboBox QAbstractItemView { background:#18251f; selection-background-color:#34513b; }
QTableWidget { background:#142119; alternate-background-color:#1b2b20; border:1px solid #33463b; gridline-color:#33463b; selection-background-color:#34553e; }
QHeaderView::section { background:#233629; color:#d6ff42; padding:10px; border:0; border-bottom:1px solid #405448; font-weight:600; }
QTableWidget::item { padding:7px; }
QTableWidget::item:selected { background:#34553e; color:#fff; }
QScrollArea { border:0; }
QProgressBar { border:0; background:#25372b; border-radius:5px; height:22px; text-align:center; }
QProgressBar::chunk { background:#4f8e64; border-radius:5px; }
QCheckBox { spacing:10px; }
QToolTip { color:#f2f6ee; background:#233629; border:1px solid #607b65; }
"""

def label(text, name=None):
    widget=QLabel(text)
    widget.setWordWrap(True)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if name:widget.setObjectName(name)
    return widget

def button(text, callback, primary=False):
    widget=QPushButton(text)
    if primary:widget.setObjectName('primary')
    widget.clicked.connect(callback)
    return widget

def entry(name, value='', password=False):
    widget=QLineEdit(str(value));widget.setObjectName(name);widget.setAccessibleName(name)
    if password:widget.setEchoMode(QLineEdit.EchoMode.Password)
    return widget

def choice(name, items, selected=None):
    widget=QComboBox();widget.setObjectName(name)
    for text,value in items:widget.addItem(str(text),value)
    if selected is not None:
        index=widget.findData(selected)
        if index>=0:widget.setCurrentIndex(index)
    return widget

def integer(name, value=0, maximum=100, minimum=0):
    widget=QSpinBox();widget.setObjectName(name);widget.setRange(minimum,maximum);widget.setValue(value)
    return widget

def calendar(name, value):
    widget=QDateEdit(QDate.fromString(str(value),'yyyy-MM-dd'))
    widget.setObjectName(name);widget.setCalendarPopup(True);widget.setDisplayFormat('dd.MM.yyyy')
    return widget

def card():
    widget=QFrame();widget.setObjectName('card')
    layout=QVBoxLayout(widget);layout.setContentsMargins(18,16,18,16);layout.setSpacing(12)
    return widget,layout

def table(name, headers):
    widget=QTableWidget(0,len(headers));widget.setObjectName(name)
    widget.setHorizontalHeaderLabels(headers)
    widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    widget.setAlternatingRowColors(True);widget.verticalHeader().hide()
    widget.verticalHeader().setDefaultSectionSize(43)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    widget.horizontalHeader().setSortIndicator(0,Qt.SortOrder.AscendingOrder)
    widget.setMinimumHeight(210)
    return widget

def fill_table(widget, rows, keys, records=None):
    widget.setSortingEnabled(False);widget.setRowCount(len(rows))
    for i,row in enumerate(rows):
        for j,key in enumerate(keys):
            value=row[key] if isinstance(row,dict) else row[j]
            item=QTableWidgetItem()
            item.setData(Qt.ItemDataRole.DisplayRole,value)
            item.setToolTip(str(value))
            if j==0 and records is not None:item.setData(Qt.ItemDataRole.UserRole,records[i])
            widget.setItem(i,j,item)
    widget.setSortingEnabled(True)

def selected_record(widget):
    row=widget.currentRow()
    return widget.item(row,0).data(Qt.ItemDataRole.UserRole) if row>=0 and widget.item(row,0) else None

class FormDialog(QDialog):
    def __init__(self,parent,title,on_save):
        super().__init__(parent)
        self.setWindowTitle(title);self.setMinimumWidth(530)
        self.fields={};self.on_save=on_save
        layout=QVBoxLayout(self);layout.setContentsMargins(24,22,24,22);layout.setSpacing(14)
        layout.addWidget(label(title,'title'))
        self.form=QFormLayout();self.form.setSpacing(12)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        layout.addLayout(self.form)
        self.error=label('','notice');layout.addWidget(self.error)
        self.buttons=QDialogButtonBox()
        self.save_button=self.buttons.addButton('Сақтау',QDialogButtonBox.ButtonRole.AcceptRole)
        self.save_button.setObjectName('save')
        self.buttons.addButton('Бас тарту',QDialogButtonBox.ButtonRole.RejectRole)
        self.buttons.accepted.connect(self.submit);self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def add(self,key,title,widget):
        self.fields[key]=widget;self.form.addRow(title,widget);return widget

    def values(self):
        result={}
        for key,widget in self.fields.items():
            if isinstance(widget,QComboBox):value=widget.currentData()
            elif isinstance(widget,QDateEdit):value=widget.date().toString('yyyy-MM-dd')
            elif isinstance(widget,QSpinBox):value=str(widget.value())
            elif isinstance(widget,QCheckBox):value=widget.isChecked()
            else:value=widget.text()
            result[key]=value
        return result

    def submit(self):
        import sqlite3
        try:self.on_save(self.values())
        except (ValueError,sqlite3.Error,OSError) as exc:
            self.error.setText(str(exc));return
        self.accept()
