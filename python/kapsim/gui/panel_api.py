"""Panel y proceso de la API local del editor."""

from pathlib import Path
import sys

from PySide6.QtCore import QObject, QProcess, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox,
    QTextBrowser, QToolButton, QVBoxLayout,
)

from ..sesion_api import archivo_sesion, leer_sesion
from .ejemplos_api import ejemplo


class PanelAPI(QDialog):
    def __init__(self, control):
        super().__init__(control.ventana)
        self.control = control
        self.setWindowTitle('KAPSIM · API local')
        self.setObjectName('PanelAPI')
        self.resize(660, 350)
        layout = QVBoxLayout(self)
        self.estado = QLabel()
        self.estado.setObjectName('estadoAPI')
        layout.addWidget(self.estado)
        formulario = QFormLayout()
        layout.addLayout(formulario)

        self.directorio = QLineEdit(str(control.directorio))
        self.directorio.setReadOnly(True)
        self.elegir = QPushButton('Elegir carpeta…')
        self.elegir.clicked.connect(self._elegir)
        self._fila(formulario, 'Modelos en', self.directorio, self.elegir)

        self.puerto = QSpinBox()
        self.puerto.setRange(0, 65535)
        self.puerto.setSpecialValueText('Automático')
        self.puerto.setValue(control.puerto)
        self.puerto.valueChanged.connect(control.elegir_puerto)
        self.puerto.setToolTip('Use 0 para elegir un puerto disponible o un valor entre 1024 y 65535.')
        formulario.addRow('Puerto', self.puerto)

        self.url = QLineEdit()
        self.url.setReadOnly(True)
        self.copiar_url = QPushButton('Copiar URL')
        self.copiar_url.clicked.connect(lambda: self._copiar(self.url.text(), 'URL copiada.'))
        self._fila(formulario, 'URL', self.url, self.copiar_url)

        self.token = QLineEdit()
        self.token.setReadOnly(True)
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.mostrar = QCheckBox('Mostrar')
        self.mostrar.toggled.connect(self._mostrar_token)
        self.copiar_token = QPushButton('Copiar token')
        self.copiar_token.clicked.connect(lambda: self._copiar(self.token.text(), 'Token copiado.'))
        self.regenerar = QPushButton('Regenerar')
        self.regenerar.setToolTip('Invalida el token anterior. Las simulaciones en curso continúan.')
        self.regenerar.clicked.connect(control.regenerar)
        self._fila(formulario, 'Token Bearer', self.token, self.mostrar, self.copiar_token, self.regenerar)

        self.lenguaje = QComboBox()
        self.lenguaje.addItems(['Python', 'MATLAB', 'curl', 'PowerShell'])
        self.copiar_ejemplo = QPushButton('Copiar ejemplo')
        self.copiar_ejemplo.clicked.connect(self._copiar_ejemplo)
        self._fila(formulario, 'Ejemplo', self.lenguaje, self.copiar_ejemplo)

        self.auto = QCheckBox('Iniciar automáticamente con la GUI')
        self.auto.setChecked(control.auto)
        self.auto.toggled.connect(control.elegir_auto)
        layout.addWidget(self.auto)

        self.mensaje = QLabel()
        self.mensaje.setWordWrap(True)
        self.mensaje.setMinimumHeight(self.mensaje.fontMetrics().height() * 2)
        layout.addWidget(self.mensaje)
        layout.addStretch()

        botones = QHBoxLayout()
        self.iniciar = QPushButton('Iniciar servidor')
        self.iniciar.clicked.connect(control.iniciar)
        self.detener = QPushButton('Detener')
        self.detener.clicked.connect(control.detener)
        self.docs = QPushButton('Abrir documentación')
        self.docs.clicked.connect(control.abrir_documentacion)
        botones.addWidget(self.iniciar)
        botones.addWidget(self.detener)
        botones.addStretch()
        botones.addWidget(self.docs)
        layout.addLayout(botones)
        self.actualizar()

    @staticmethod
    def _fila(formulario, etiqueta, campo, *botones):
        fila = QHBoxLayout()
        fila.addWidget(campo, 1)
        for boton in botones:
            fila.addWidget(boton)
        formulario.addRow(etiqueta, fila)

    def _elegir(self):
        carpeta = QFileDialog.getExistingDirectory(self, 'Directorio de modelos', str(self.control.directorio))
        if carpeta:
            self.control.elegir_directorio(carpeta)
            self.directorio.setText(carpeta)

    def _mostrar_token(self, visible):
        self.token.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)

    def _copiar(self, texto, aviso):
        QApplication.clipboard().setText(texto)
        self.mensaje.setText(aviso)

    def _copiar_ejemplo(self):
        self._copiar(ejemplo(self.lenguaje.currentText(), archivo_sesion(self.control.directorio)),
                     'Ejemplo copiado. Lee la URL y el token del perfil local.')

    def actualizar(self):
        control = self.control
        activa = control.estado == 'escuchando'
        detenida = control.estado == 'detenida'
        self.estado.setText(control.texto_estado)
        self.url.setText(control.url)
        self.token.setText(control.token)
        self.mensaje.setText(control.mensaje)
        if not activa:
            self.mostrar.setChecked(False)
        for boton in (self.copiar_url, self.copiar_token, self.docs, self.mostrar):
            boton.setEnabled(activa)
        self.copiar_ejemplo.setEnabled(activa)
        self.regenerar.setEnabled(activa and not control.rotando)
        for campo in (self.iniciar, self.puerto, self.elegir):
            campo.setEnabled(detenida)
        self.detener.setEnabled(control.estado in ('iniciando', 'escuchando'))


class ApiGUI(QObject):
    def __init__(self, ventana, menu, ayuda):
        super().__init__(ventana)
        self.ventana = ventana
        prefs = ventana.preferencias
        self.directorio = Path(prefs.value('api/directorio', str(Path.cwd() / 'datos_api')))
        self.puerto = prefs.value('api/puerto', 0, type=int)
        self.auto = prefs.value('api/auto', False, type=bool)
        self.estado = 'detenida'
        self.url = self.token = self.mensaje = ''
        self.rotando = self.cierre_pendiente = False
        self.panel = None
        self.guia = None
        self._salida = b''

        self.proceso = None
        self.limite = QTimer(self)
        self.limite.setSingleShot(True)
        self.limite.timeout.connect(self._sin_respuesta)

        self.indicador = QToolButton(ventana)
        self.indicador.setObjectName('indicadorAPI')
        self.indicador.setToolTip('Abrir el panel de la API local')
        self.indicador.setAutoRaise(True)
        self.indicador.clicked.connect(self.abrir)
        ventana.statusBar().addPermanentWidget(self.indicador)
        menu.addAction('API', self.abrir)
        ayuda.addAction('API · Primeros pasos', self.abrir_guia)
        self._actualizar()
        if self.auto:
            QTimer.singleShot(0, self, self.iniciar)

    @property
    def texto_estado(self):
        if self.estado == 'escuchando':
            return 'API escuchando en ' + self.url.removeprefix('http://')
        return {'detenida': 'API detenida', 'iniciando': 'Iniciando API…',
                'deteniendo': 'Deteniendo API…'}[self.estado]

    def _actualizar(self):
        self.indicador.setText(self.texto_estado)
        if self.panel is not None:
            self.panel.actualizar()

    def abrir(self):
        if self.panel is None:
            self.panel = PanelAPI(self)
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def elegir_directorio(self, ruta):
        self.directorio = Path(ruta).resolve()
        self.ventana.preferencias.setValue('api/directorio', str(self.directorio))

    def elegir_puerto(self, puerto):
        self.puerto = puerto
        self.ventana.preferencias.setValue('api/puerto', puerto)

    def elegir_auto(self, auto):
        self.auto = auto
        self.ventana.preferencias.setValue('api/auto', auto)

    def iniciar(self):
        if self.estado != 'detenida' or self.cierre_pendiente:
            return
        if self.puerto and not 1024 <= self.puerto <= 65535:
            self.mensaje = 'Usa un puerto entre 1024 y 65535 o selecciona Automático.'
            self._actualizar()
            return
        if self.proceso is None:
            self.proceso = QProcess(self)
            self.proceso.readyReadStandardOutput.connect(self._leer_salida)
            self.proceso.readyReadStandardError.connect(self._leer_error)
            self.proceso.finished.connect(self._terminado)
            self.proceso.errorOccurred.connect(self._error)
            QApplication.instance().aboutToQuit.connect(self._salir)
        self._salida = b''
        self.estado, self.mensaje = 'iniciando', ''
        self._actualizar()
        self.limite.start(15000)
        self.proceso.start(sys.executable, [
            '-B', '-u', '-X', 'utf8', '-m', 'kapsim.servicio.lanzar_api',
            '--directorio', str(self.directorio), '--puerto', str(self.puerto),
        ])

    def detener(self):
        if self.estado in ('detenida', 'deteniendo'):
            return
        self.estado = 'deteniendo'
        self._actualizar()
        self.limite.start(10000)
        self.proceso.write(b'detener\n')
        self.proceso.closeWriteChannel()

    def regenerar(self):
        if self.estado != 'escuchando' or self.rotando:
            return
        self.rotando = True
        self.mensaje = 'Regenerando token…'
        self._actualizar()
        self.proceso.write(b'regenerar\n')

    def _leer_salida(self):
        self._salida += bytes(self.proceso.readAllStandardOutput())
        while b'\n' in self._salida:
            linea, self._salida = self._salida.split(b'\n', 1)
            mensaje = linea.decode('utf-8', 'replace').strip()
            if mensaje.startswith('ERROR '):
                self.mensaje = mensaje.removeprefix('ERROR ')
                self.rotando = False
            if mensaje in ('LISTO', 'ROTADO') and self.estado != 'deteniendo':
                try:
                    self.url, self.token = leer_sesion(archivo_sesion(self.directorio))
                except (ValueError, OSError):
                    self.mensaje = 'No se pudo leer el perfil de sesión.'
                    self.detener()
                else:
                    self.estado = 'escuchando'
                    self.mensaje = 'Token regenerado.' if mensaje == 'ROTADO' else ''
                    self.rotando = False
                    self.limite.stop()
            self._actualizar()

    def _leer_error(self):
        salida = bytes(self.proceso.readAllStandardError())
        if b'ModuleNotFoundError' in salida:
            self.mensaje = 'Faltan dependencias del servidor. Instala kapsim[api] en este entorno.'
            self._actualizar()

    def _error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.mensaje = 'No se pudo iniciar el proceso del servidor local.'
            self._terminado(-1)

    def _terminado(self, codigo, *args):
        self._leer_salida()
        self._leer_error()
        self.limite.stop()
        if self.estado != 'deteniendo' and codigo and not self.mensaje:
            self.mensaje = 'El servidor local terminó con un error.'
        if self.estado == 'deteniendo' and self.mensaje in ('Token regenerado.', 'Regenerando token…'):
            self.mensaje = ''
        self.estado = 'detenida'
        self.url = self.token = ''
        self.rotando = False
        self._actualizar()
        if self.cierre_pendiente:
            QTimer.singleShot(0, self, self.ventana.close)

    def _sin_respuesta(self):
        self.mensaje = 'El proceso del servidor dejó de responder.'
        self.proceso.kill()
        self._actualizar()

    def preparar_cierre(self):
        """Devuelve True mientras el cierre normal del proceso sigue en curso."""
        if self.estado == 'detenida':
            return False
        self.cierre_pendiente = True
        self.detener()
        return True

    def _salir(self):
        if self.proceso.state() != QProcess.ProcessState.NotRunning:
            self.detener()
            # En una salida directa de QApplication ya no queda un bucle Qt.
            if not self.proceso.waitForFinished(10000):
                self.proceso.kill()
                self.proceso.waitForFinished(1000)

    def abrir_documentacion(self):
        if self.url and not QDesktopServices.openUrl(QUrl(self.url + '/ayuda-api')):
            self.mensaje = 'No se pudo abrir el navegador. Abre /ayuda-api desde la URL del panel.'
            self._actualizar()

    def abrir_guia(self):
        if self.guia is None:
            paquete = Path(__file__).resolve().parents[1]
            for carpeta in (paquete / 'docs', paquete.parents[1] / 'docs'):
                guia = carpeta / 'API_PRIMEROS_PASOS.md'
                if guia.is_file():
                    break
            else:
                QMessageBox.information(self.ventana, 'API · Primeros pasos',
                                        'Abre Herramientas → API para iniciar el servidor y consultar la documentación.')
                return
            self.guia = QDialog(self.ventana)
            self.guia.setWindowTitle('KAPSIM · API · Primeros pasos')
            self.guia.resize(740, 590)
            layout = QVBoxLayout(self.guia)
            vista = QTextBrowser()
            vista.setSource(QUrl.fromLocalFile(str(guia)))
            layout.addWidget(vista)
            boton = QPushButton('Abrir panel API')
            boton.clicked.connect(self.abrir)
            layout.addWidget(boton)
        self.guia.show()
        self.guia.raise_()
