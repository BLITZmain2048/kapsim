"""Tema e iconos propios; utiliza la tipografía y el escalado nativos de Qt."""
from pathlib import Path
from PySide6.QtGui import QIcon,QFontDatabase,QFont,QPalette,QColor
from PySide6.QtWidgets import QApplication

def icono(nombre):return QIcon(str(Path(__file__).parent/'iconos'/(nombre+'.svg')))

def aplicar_tema(app,oscuro=True):
    # QSS pertenece a QApplication: crear otra ventana no repule widgets existentes.
    if getattr(app,'_kapsim_tema',None) is bool(oscuro):return False
    if not QFontDatabase.families():
        import os
        for nombre in ('segoeui.ttf','arial.ttf'):
            ruta=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/nombre
            if ruta.is_file():
                id=QFontDatabase.addApplicationFont(str(ruta))
                if id>=0:app.setFont(QFont(QFontDatabase.applicationFontFamilies(id)[0],10));break
    colores=dict(fondo='#111827',panel='#182336',texto='#e5edf7',borde='#31405a',campo='#111b2c',hover='#273751') if oscuro else dict(fondo='#f1f5f9',panel='#ffffff',texto='#24334a',borde='#d0dae8',campo='#f8fafc',hover='#e4eef7')
    p=QPalette();p.setColor(QPalette.Window,QColor(colores['panel']));p.setColor(QPalette.WindowText,QColor(colores['texto']));p.setColor(QPalette.Base,QColor(colores['campo']));p.setColor(QPalette.Text,QColor(colores['texto']));p.setColor(QPalette.Button,QColor(colores['panel']));p.setColor(QPalette.ButtonText,QColor(colores['texto']));p.setColor(QPalette.Highlight,QColor('#167e87'));p.setColor(QPalette.HighlightedText,QColor('#ffffff'));p.setColor(QPalette.ToolTipBase,QColor(colores['panel']));p.setColor(QPalette.ToolTipText,QColor(colores['texto']));app.setPalette(p)
    app.setStyleSheet("""
    QWidget { color: %(texto)s; }
    QMainWindow, QDialog { background: %(fondo)s; }
    QDockWidget { font-weight: 600; }
    QDockWidget::title { padding: 9px; background: %(panel)s; }
    QTreeWidget, QListWidget, QTableWidget, QScrollArea { background: %(panel)s; border: 1px solid %(borde)s; border-radius: 5px; }
    QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { background: %(campo)s; border: 1px solid %(borde)s; border-radius: 5px; padding: 6px; selection-background-color: #167e87; }
    QToolButton#SimularDestacado { background: #0f766e; color: white; border: 1px solid #14b8a6; border-radius: 5px; padding: 8px 14px; font-weight: 600; }
    QToolButton#SimularDestacado:hover { background: #115e59; }
    QLineEdit:focus, QPlainTextEdit:focus { border-color: #0ea5a4; }
    QLineEdit[invalido=true], QPlainTextEdit[invalido=true] { border: 1px solid #ef6464; }
    QPushButton, QToolButton { background: %(panel)s; border: 1px solid %(borde)s; border-radius: 5px; padding: 6px 10px; }
    QPushButton:hover, QToolButton:hover { background: %(hover)s; border-color: #0ea5a4; }
    QToolBar { background: %(panel)s; border: 0; spacing: 6px; padding: 6px; }
    QToolBar::separator { background: %(borde)s; width: 1px; margin: 5px; }
    QMenuBar, QMenu, QStatusBar { background: %(panel)s; }
    QMenu::item { padding: 7px 22px; }
    QMenu::item:selected, QTreeWidget::item:selected, QListWidget::item:selected { background: #167e87; color: white; }
    QTreeWidget::item, QListWidget::item { padding: 5px; }
    QTabWidget::pane { border: 1px solid %(borde)s; background: %(panel)s; }
    QTabBar::tab { background: %(campo)s; border: 1px solid %(borde)s; padding: 6px 12px; }
    QTabBar::tab:selected { background: %(panel)s; border-bottom: 2px solid #0ea5a4; }
    QTabBar::tab:hover:!selected { background: %(hover)s; }
    QHeaderView::section { background: %(campo)s; border: 1px solid %(borde)s; padding: 4px 6px; }
    QSplitter::handle { background: %(borde)s; }
    QScrollBar:vertical { background: %(campo)s; width: 11px; }
    QScrollBar::handle:vertical { background: %(borde)s; border-radius: 4px; min-height: 24px; }
    QToolTip { background: %(panel)s; color: %(texto)s; border: 1px solid %(borde)s; padding: 5px; }
    """ % colores)
    app._kapsim_tema=bool(oscuro);app._kapsim_aplicaciones_tema=getattr(app,'_kapsim_aplicaciones_tema',0)+1
    return True
