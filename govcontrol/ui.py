"""Ventana del panel, con el aspecto del tema Animatek de Bitwig (el de KA6 y Facecam Control).

Una tarjeta por luz. Todo lo que puede va por la LAN (al momento, sin límite); lo que la
LAN no tiene (escenas, DreamView, cada barra por separado) va por la nube, y también todo
si una luz no contesta por LAN.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QColorDialog, QComboBox, QFrame, QGraphicsScene,
                               QGraphicsView, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
                               QPushButton, QSlider, QVBoxLayout, QWidget)

from . import govee
from .govee import ErrorNube, Luz
from .sincro import DISPOSICIONES, Sincro

AQUI = Path(__file__).parent

# Paleta del tema «Animatek» de Bitwig (Bitwig-Mods/themes/animatek/generar.py)
G0, G1, G2, G3, G4, G5 = "#0D0F13", "#14161C", "#1A1D25", "#1F232C", "#262B36", "#2E3340"
G7 = "#3D4357"
TXT, TXT_2, TXT_3, TXT_5 = "#E2E8F0", "#D0D6E0", "#9AA2B5", "#5A6375"
AZUL, AZUL_H, AZUL_C, AMBAR, VERDE, ROJO = ("#2C7FFF", "#1C63D9", "#5C9DFF", "#FD9A00",
                                            "#24B979", "#E5484D")

STYLE = f"""
QWidget {{ background: {G0}; color: {TXT}; font-family: Inter; font-size: 15pt; }}
QToolTip {{ background: {G3}; color: {TXT}; border: 1px solid {G5}; }}
QFrame#card {{ background: {G2}; border: 1px solid {G0}; border-radius: 4px; }}
QFrame#card QLabel, QFrame#card QWidget {{ background: transparent; }}
QLabel#cardTitle {{ background: {G4}; color: {TXT_2}; font-weight: 700; font-size: 15pt;
                    padding: 8px 16px; border-bottom: 1px solid {G0};
                    border-top-left-radius: 4px; border-top-right-radius: 4px; }}
QLabel#key {{ color: {TXT_3}; }}
QLabel#key:disabled {{ color: {TXT_5}; }}
QLabel#val {{ color: {AZUL_C}; font-size: 13pt; font-weight: 600; }}
QLabel#val:disabled {{ color: {TXT_5}; }}
QLabel#title {{ font-size: 22pt; font-weight: 800; }}
QLabel#status {{ color: {TXT_3}; font-size: 13pt; }}
QPushButton {{ background: {G4}; color: {TXT_2}; border: 1px solid {G0}; border-radius: 3px;
               padding: 6px 14px; font-weight: 700; }}
QPushButton:hover {{ background: {G5}; }}
QPushButton:checked {{ background: {AZUL}; color: white; border-color: {AZUL_H}; }}
QPushButton:disabled {{ color: {TXT_5}; background: {G3}; }}
QPushButton#power {{ font-size: 17pt; padding: 10px 18px; }}
QPushButton#power:checked {{ background: {VERDE}; border-color: {VERDE}; color: {G0}; }}
QPushButton#muestra {{ border: 2px solid {G0}; border-radius: 4px; padding: 0; }}
QPushButton#muestra:hover {{ border-color: {TXT}; }}
QComboBox {{ background: {G4}; color: {TXT_2}; border: 1px solid {G0}; border-radius: 3px;
             padding: 4px 10px; font-weight: 600; }}
QComboBox:hover {{ background: {G5}; }}
QComboBox:disabled {{ color: {TXT_5}; background: {G3}; }}
QComboBox QAbstractItemView {{ background: {G3}; color: {TXT}; border: 1px solid {G5};
             selection-background-color: {AZUL}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QSlider::groove:horizontal {{ background: {G0}; height: 8px; border: 1px solid {G5}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {AZUL}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {G7}; border: 1px solid {TXT_3};
             width: 14px; height: 24px; margin: -9px 0; border-radius: 2px; }}
QSlider#kelvin::groove:horizontal {{ border: 1px solid {G5};
             background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                         stop:0 #FF8A2A, stop:0.45 #FFE6C8, stop:1 #BFD8FF); }}
QSlider#kelvin::sub-page:horizontal {{ background: transparent; }}
"""

DIALOGO = f"""
QWidget {{ background: {G2}; color: {TXT}; font-family: Inter; font-size: 13pt; }}
QLineEdit, QSpinBox {{ background: {G0}; border: 1px solid {G5}; padding: 3px; }}
QPushButton {{ background: {G4}; color: {TXT_2}; border: 1px solid {G0}; border-radius: 3px;
               padding: 6px 14px; font-weight: 700; }}
"""

DESIGN_W, DESIGN_H = 1740, 780

# (nombre, rgb) o (nombre, kelvin) para los blancos
MUESTRAS = [("Rojo", (255, 0, 0)), ("Naranja", (255, 72, 10)), ("Ámbar", (253, 154, 0)),
            ("Amarillo", (255, 220, 0)), ("Verde", (0, 255, 60)), ("Cian", (0, 220, 255)),
            ("Azul", (0, 100, 255)), ("Violeta", (140, 40, 255)), ("Rosa", (255, 40, 160)),
            ("Blanco cálido", 2700), ("Blanco neutro", 4000), ("Blanco frío", 6500)]
KELVIN_MUESTRA = {2700: "#FFC68A", 4000: "#FFE9D1", 6500: "#E8F0FF"}

# interruptores de la nube que se enseñan, por instancia
INTERRUPTORES = [("dreamViewToggle", "DreamView",
                  "La sincronización con la cámara o la pantalla de Govee"),
                 ("leftLightToggle", "Izquierda", "Enciende o apaga solo la barra izquierda"),
                 ("rightLightToggle", "Derecha", "Enciende o apaga solo la barra derecha"),
                 ("gradientToggle", "Degradado", "Funde los colores entre segmentos")]

SEGMENTOS = 20          # colores por luz en la sincronización (las dos barras juntas)
PAUSA_TRAS_TOCAR = 2.5   # s sin hacer caso al estado leído después de mandar algo


def logo_label(size: int) -> QLabel:
    lab = QLabel()
    r = QSvgRenderer(str(AQUI / "logo.svg"))
    if r.isValid():
        dpr = QApplication.instance().devicePixelRatio()
        pm = QPixmap(int(size * dpr), int(size * dpr))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        r.render(p)
        p.end()
        pm.setDevicePixelRatio(dpr)
        lab.setPixmap(pm)
    lab.setFixedSize(size, size)
    lab.setToolTip("Animatek")
    return lab


def etiqueta(texto: str, nombre: str = "key") -> QLabel:
    l = QLabel(texto)
    l.setObjectName(nombre)
    return l


class ScaledView(QGraphicsView):
    """El panel entero escalado a la ventana, manteniendo la proporción (como KA6 Control)."""

    def __init__(self, block: QWidget, parent=None):
        super().__init__(parent)
        self.block = block
        self.setScene(QGraphicsScene(self))
        self.scene().addWidget(block)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.setBackgroundBrush(QColor(G0))
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing
                            | QPainter.SmoothPixmapTransform)
        self.setAlignment(Qt.AlignCenter)

    def set_block_size(self) -> None:
        want = QSize(DESIGN_W, DESIGN_H).expandedTo(self.block.minimumSizeHint())
        if self.block.size() != want:
            self.block.resize(want)
        # siempre: Qt también agranda el bloque por su cuenta cuando crece lo de dentro
        r = QRectF(0, 0, self.block.width(), self.block.height())
        if self.scene().sceneRect() != r:
            self.scene().setSceneRect(r)
        self.fit()

    def fit(self) -> None:
        self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        self.fit()


class Puente(QObject):
    """Lleva al hilo de la interfaz lo que llega de otros hilos (LAN y nube)."""
    lan = Signal(str, dict)
    hecho = Signal(object)


# --- Tarjeta de una luz -----------------------------------------------------

class TarjetaLuz(QFrame):
    def __init__(self, ventana: "MainWindow", luz: Luz):
        super().__init__()
        self.v = ventana
        self.luz = luz
        self.tocada = 0.0
        self.setObjectName("card")
        o = QVBoxLayout(self)
        o.setContentsMargins(0, 0, 0, 0)
        o.setSpacing(0)
        self.titulo = etiqueta("", "cardTitle")
        o.addWidget(self.titulo)
        cuerpo = QWidget()
        o.addWidget(cuerpo, 1)
        g = QGridLayout(cuerpo)
        g.setContentsMargins(18, 14, 18, 16)
        g.setHorizontalSpacing(16)
        g.setVerticalSpacing(14)
        g.setColumnStretch(1, 1)
        g.setColumnMinimumWidth(0, 130)

        # conexión y encendido
        self.conexion = etiqueta("")
        self.power = QPushButton("Apagada")
        self.power.setObjectName("power")
        self.power.setCheckable(True)
        self.power.setCursor(Qt.PointingHandCursor)
        self.power.clicked.connect(self.al_power)
        g.addWidget(self.power, 0, 0, 1, 2)
        g.addWidget(self.conexion, 0, 2, Qt.AlignRight)

        # brillo
        g.addWidget(etiqueta("Brillo"), 1, 0)
        self.brillo = QSlider(Qt.Horizontal)
        self.brillo.setRange(1, 100)
        self.brillo.setCursor(Qt.PointingHandCursor)
        self.brillo_val = etiqueta("", "val")
        self.brillo_val.setMinimumWidth(70)
        self.brillo.valueChanged.connect(lambda x: self.brillo_val.setText(f"{x} %"))
        self.brillo.valueChanged.connect(self.al_brillo)
        self.brillo.sliderReleased.connect(lambda: self.al_brillo(self.brillo.value(), True))
        g.addWidget(self.brillo, 1, 1)
        g.addWidget(self.brillo_val, 1, 2)

        # color
        g.addWidget(etiqueta("Color"), 2, 0, Qt.AlignTop)
        rej = QGridLayout()
        rej.setSpacing(8)
        for i, (nombre, valor) in enumerate(MUESTRAS):
            b = QPushButton()
            b.setObjectName("muestra")
            b.setFixedSize(52, 40)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(nombre)
            fondo = (KELVIN_MUESTRA[valor] if isinstance(valor, int)
                     else "#%02X%02X%02X" % valor)
            b.setStyleSheet(f"background: {fondo};")
            b.clicked.connect(lambda _=False, x=valor: self.poner(x))
            rej.addWidget(b, i // 6, i % 6)
        otro = QPushButton("Otro…")
        otro.setCursor(Qt.PointingHandCursor)
        otro.clicked.connect(self.elegir_color)
        rej.addWidget(otro, 0, 6, 2, 1)
        g.addLayout(rej, 2, 1)
        self.muestra = QLabel()
        self.muestra.setFixedSize(70, 88)
        g.addWidget(self.muestra, 2, 2, Qt.AlignTop)

        # temperatura
        g.addWidget(etiqueta("Blanco"), 3, 0)
        self.kelvin = QSlider(Qt.Horizontal)
        self.kelvin.setObjectName("kelvin")
        self.kelvin.setRange(2000, 9000)
        self.kelvin.setSingleStep(100)
        self.kelvin.setPageStep(500)
        self.kelvin.setCursor(Qt.PointingHandCursor)
        self.kelvin_val = etiqueta("", "val")
        self.kelvin.valueChanged.connect(lambda x: self.kelvin_val.setText(f"{x} K"))
        self.kelvin.valueChanged.connect(self.al_kelvin)
        self.kelvin.sliderReleased.connect(lambda: self.al_kelvin(self.kelvin.value(), True))
        g.addWidget(self.kelvin, 3, 1)
        g.addWidget(self.kelvin_val, 3, 2)

        # escenas (nube)
        g.addWidget(etiqueta("Escena"), 4, 0)
        fila = QHBoxLayout()
        fila.setSpacing(8)
        self.escenas = QComboBox()
        self.escenas.setCursor(Qt.PointingHandCursor)
        self.escenas.setMaxVisibleItems(18)
        # si no, toma el ancho de la escena de nombre más largo y empuja la ventana
        self.escenas.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.escenas.setMinimumContentsLength(14)
        self.escenas.addItem("Cargando…")
        self.escenas.setEnabled(False)
        self.b_escena = QPushButton("Poner")
        self.b_escena.setCursor(Qt.PointingHandCursor)
        self.b_escena.setEnabled(False)
        self.b_escena.clicked.connect(self.poner_escena)
        fila.addWidget(self.escenas, 1)
        fila.addWidget(self.b_escena)
        g.addLayout(fila, 4, 1, 1, 2)

        # interruptores (nube)
        self.extras = QHBoxLayout()
        self.extras.setSpacing(8)
        self.botones_extra: dict[str, QPushButton] = {}
        g.addWidget(etiqueta("Extras"), 5, 0)
        g.addLayout(self.extras, 5, 1, 1, 2)
        self.extras.addStretch(1)

        # sincronizar con la pantalla (LAN, modo razer)
        g.addWidget(etiqueta("Pantalla"), 6, 0)
        fila = QHBoxLayout()
        fila.setSpacing(8)
        self.b_sincro = QPushButton("Sincronizar")
        self.b_sincro.setCheckable(True)
        self.b_sincro.setCursor(Qt.PointingHandCursor)
        self.b_sincro.setToolTip("Los colores de los bordes de la pantalla, en tiempo real.\n"
                                 "La primera vez KDE pregunta qué pantalla compartir.")
        self.b_sincro.clicked.connect(self.al_sincro)
        self.disposicion = QComboBox()
        self.disposicion.setCursor(Qt.PointingHandCursor)
        for clave, texto in DISPOSICIONES:
            self.disposicion.addItem(texto, clave)
        self.disposicion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.disposicion.setMinimumContentsLength(12)
        guardada = self.v.ajustes.value(f"disposicion/{luz.device}", "laterales")
        self.disposicion.setCurrentIndex(max(0, self.disposicion.findData(guardada)))
        self.b_invertir = QPushButton("Invertir")
        self.b_invertir.setCheckable(True)
        self.b_invertir.setCursor(Qt.PointingHandCursor)
        self.b_invertir.setToolTip("Da la vuelta al orden de los colores en cada barra")
        self.b_invertir.setChecked(self.v.ajustes.value(f"invertir/{luz.device}", False, bool))
        self.disposicion.currentIndexChanged.connect(self.al_ajuste_sincro)
        self.b_invertir.toggled.connect(self.al_ajuste_sincro)
        fila.addWidget(self.b_sincro)
        fila.addWidget(self.disposicion, 1)
        fila.addWidget(self.b_invertir)
        g.addLayout(fila, 6, 1, 1, 2)

        self.t_brillo = QTimer(self, singleShot=True, interval=120)
        self.t_brillo.timeout.connect(lambda: self.al_brillo(self.brillo.value(), True))
        self.t_kelvin = QTimer(self, singleShot=True, interval=150)
        self.t_kelvin.timeout.connect(lambda: self.al_kelvin(self.kelvin.value(), True))

        self.actualizar()

    # --- pintar el estado ---------------------------------------------------

    def poner_interruptores(self) -> None:
        for inst, texto, ayuda in INTERRUPTORES:
            if inst in self.luz.capacidades and inst not in self.botones_extra:
                b = QPushButton(texto)
                b.setCheckable(True)
                b.setCursor(Qt.PointingHandCursor)
                b.setToolTip(ayuda + "\n(va por la nube; Govee no dice en qué estado está)")
                b.clicked.connect(lambda si, i=inst: self.v.nube_hacer(
                    self.luz, lambda n: n.interruptor(self.luz, i, si)))
                self.extras.insertWidget(self.extras.count() - 1, b)
                self.botones_extra[inst] = b
                self.v.view.set_block_size()

    def actualizar(self) -> None:
        l = self.luz
        self.titulo.setText(f"{l.titulo()}    ·    {l.sku}" if l.sku else l.titulo())
        if l.en_lan:
            self.conexion.setText(f"LAN · {l.ip}")
            self.conexion.setStyleSheet(f"color: {VERDE};")
        elif self.v.nube:
            self.conexion.setText("Por la nube")
            self.conexion.setStyleSheet(f"color: {AMBAR};")
        else:
            self.conexion.setText("Sin conexión")
            self.conexion.setStyleSheet(f"color: {ROJO};")
        self.poner_interruptores()
        self.b_sincro.setEnabled(bool(self.v.sincro) and l.en_lan)
        if time.time() - self.tocada < PAUSA_TRAS_TOCAR:
            return
        for w in (self.power, self.brillo, self.kelvin):
            w.blockSignals(True)
        if l.encendida is not None:
            self.power.setChecked(l.encendida)
        self.power.setText("Encendida" if self.power.isChecked() else "Apagada")
        if l.brillo:
            self.brillo.setValue(l.brillo)
            self.brillo_val.setText(f"{l.brillo} %")
        if l.kelvin:
            self.kelvin.setValue(l.kelvin)
        self.kelvin_val.setText(f"{l.kelvin} K" if l.kelvin else "—")
        for w in (self.power, self.brillo, self.kelvin):
            w.blockSignals(False)
        if l.kelvin:
            fondo = KELVIN_MUESTRA.get(min(KELVIN_MUESTRA, key=lambda k: abs(k - l.kelvin)))
        elif l.color:
            fondo = "#%02X%02X%02X" % l.color
        else:
            fondo = G3
        if l.encendida is False:
            fondo = G1
        self.muestra.setStyleSheet(f"background: {fondo}; border: 2px solid {G0}; border-radius: 4px;")

    # --- órdenes --------------------------------------------------------------

    def _tocar(self) -> None:
        self.tocada = time.time()

    def al_power(self, si: bool) -> None:
        self._tocar()
        self.luz.encendida = si
        self.power.setText("Encendida" if si else "Apagada")
        self.v.mandar(self.luz, "encender", si)
        self.actualizar()

    def al_brillo(self, valor: int, ya: bool = False) -> None:
        self._tocar()
        if not ya:
            # la LAN aguanta ráfagas; la nube no: por la nube solo al soltar
            if self.luz.en_lan:
                self.t_brillo.start()
            return
        if self.luz.brillo == valor:
            return
        self.luz.brillo = valor
        self.v.mandar(self.luz, "brillo", valor)

    def al_kelvin(self, valor: int, ya: bool = False) -> None:
        self._tocar()
        if not ya:
            if self.luz.en_lan:
                self.t_kelvin.start()
            return
        if self.luz.kelvin == valor:
            return
        self.poner(valor)

    def poner(self, valor) -> None:
        """Un color (r, g, b) o un blanco en kelvin."""
        self.quitar_sincro()
        self._tocar()
        if not self.luz.encendida:
            self.power.setChecked(True)
            self.al_power(True)
        if isinstance(valor, int):
            self.luz.kelvin, self.luz.color = valor, None
            self.kelvin.blockSignals(True)
            self.kelvin.setValue(valor)
            self.kelvin.blockSignals(False)
            self.kelvin_val.setText(f"{valor} K")
            self.v.mandar(self.luz, "temperatura", valor)
        else:
            self.luz.color, self.luz.kelvin = tuple(valor), 0
            self.kelvin_val.setText("—")
            self.v.mandar(self.luz, "color", tuple(valor))
        self.tocada = 0.0   # que se pinte ya
        self.actualizar()
        self._tocar()

    def elegir_color(self) -> None:
        inicial = QColor(*self.luz.color) if self.luz.color else QColor(AZUL)
        dlg = QColorDialog(inicial, self.v)
        dlg.setWindowTitle(f"Color · {self.luz.titulo()}")
        dlg.setStyleSheet(DIALOGO)
        dlg.currentColorChanged.connect(
            lambda c: self.luz.en_lan and self.v.lan and
            self.v.lan.color(self.luz.ip, (c.red(), c.green(), c.blue())))
        if dlg.exec():
            c = dlg.selectedColor()
            self.poner((c.red(), c.green(), c.blue()))
        else:
            self.v.lan and self.luz.en_lan and self.luz.color and \
                self.v.lan.color(self.luz.ip, self.luz.color)

    def poner_lista_escenas(self, escenas: list[tuple[str, dict]] | None, error: str = "") -> None:
        self.lista_escenas = escenas or []
        self.escenas.clear()
        if escenas:
            for nombre, _ in escenas:
                self.escenas.addItem(nombre)
            self.escenas.setEnabled(True)
            self.b_escena.setEnabled(True)
        else:
            self.escenas.addItem(error or "Sin escenas")
            self.escenas.setEnabled(False)
            self.b_escena.setEnabled(False)
        self.v.view.set_block_size()

    def poner_escena(self) -> None:
        i = self.escenas.currentIndex()
        if 0 <= i < len(self.lista_escenas):
            nombre, valor = self.lista_escenas[i]
            self.quitar_sincro()
            self._tocar()
            self.v.nube_hacer(self.luz, lambda n: n.escena(self.luz, valor),
                              f"Escena «{nombre}» en {self.luz.titulo()}")


    # --- sincronizar con la pantalla ----------------------------------------------

    def al_sincro(self, si: bool) -> None:
        s = self.v.sincro
        if not s:
            return
        if si:
            self.b_sincro.setText("Sincronizando")
            s.empezar(self.luz, self.disposicion.currentData(), SEGMENTOS,
                      self.b_invertir.isChecked())
        else:
            self.b_sincro.setText("Sincronizar")
            s.parar(self.luz)

    def quitar_sincro(self) -> None:
        """Un color o una escena a mano cortan la sincronización de esa luz."""
        if self.b_sincro.isChecked():
            self.b_sincro.setChecked(False)
            self.al_sincro(False)

    def al_ajuste_sincro(self, *_):
        self.v.ajustes.setValue(f"disposicion/{self.luz.device}", self.disposicion.currentData())
        self.v.ajustes.setValue(f"invertir/{self.luz.device}", self.b_invertir.isChecked())
        if self.v.sincro:
            self.v.sincro.ajustar(self.luz, modo=self.disposicion.currentData(),
                                  invertir=self.b_invertir.isChecked())


# --- Ventana ------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Govee")
        self.ajustes = QSettings("animatek", "govee-control")
        self.luces: dict[str, Luz] = govee.leer_cache()
        self.tarjetas: dict[str, TarjetaLuz] = {}
        clave = govee.clave_api()
        self.nube = govee.Nube(clave) if clave else None
        self.hilos = ThreadPoolExecutor(max_workers=3)
        self.puente = Puente()
        self.puente.lan.connect(self.de_lan)
        self.puente.hecho.connect(lambda fn: fn())
        try:
            self.lan = govee.Lan(lambda ip, msg: self.puente.lan.emit(ip, msg))
        except OSError as e:   # el 4002 ocupado (¿otro programa de Govee?)
            self.lan = None
            self.error_lan = str(e)
        self.sincro = Sincro(self.lan, self) if self.lan else None
        if self.sincro:
            self.sincro.cambio.connect(lambda t: t and self.aviso(t))

        root = QWidget()
        root.setStyleSheet(STYLE)  # va dentro de una escena: no hereda de la ventana
        f = QFont(root.font())
        f.setPointSize(15)
        root.setFont(f)
        v = QVBoxLayout(root)
        v.setContentsMargins(24, 20, 24, 24)
        v.setSpacing(18)
        self.view = ScaledView(root)
        self.setCentralWidget(self.view)
        self.setMinimumSize(320, 200)

        head = QHBoxLayout()
        head.setSpacing(14)
        head.addWidget(logo_label(40))
        head.addWidget(etiqueta("Govee", "title"))
        self.status = etiqueta("", "status")
        self.status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        head.addWidget(self.status, 1)
        v.addLayout(head)

        self.fila = QHBoxLayout()
        self.fila.setSpacing(18)
        v.addLayout(self.fila, 1)
        self.vacio = etiqueta("Buscando luces Govee en la red…")
        self.vacio.setAlignment(Qt.AlignCenter)
        self.fila.addWidget(self.vacio)

        pie = QHBoxLayout()
        pie.setSpacing(10)
        for texto, fn in (("Encender todas", lambda: self.todas(True)),
                          ("Apagar todas", lambda: self.todas(False)),
                          ("Buscar luces", self.buscar)):
            b = QPushButton(texto)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            pie.addWidget(b)
        pie.addStretch(1)
        self.ayuda = etiqueta("")
        pie.addWidget(self.ayuda)
        v.addLayout(pie)

        for luz in self.luces.values():
            self.poner_tarjeta(luz)
        self.view.set_block_size()

        self.restoreGeometry(self.ajustes.value("geometria", b""))
        if not self.ajustes.value("geometria"):
            pantalla = QApplication.primaryScreen().availableGeometry()
            self.resize(int(pantalla.width() * 0.6), int(pantalla.width() * 0.6 * DESIGN_H / DESIGN_W))

        # estado por LAN cada 3 s; si falta alguna, buscar cada 30 s
        self.t_estado = QTimer(self, interval=3000)
        self.t_estado.timeout.connect(self.pedir_estado)
        self.t_estado.start()
        self.t_buscar = QTimer(self, interval=30000)
        self.t_buscar.timeout.connect(lambda: any(not l.en_lan for l in self.luces.values())
                                      and self.buscar())
        self.t_buscar.start()

        self.buscar()
        if self.nube:
            self.en_hilo(self.nube.dispositivos, self.de_nube_dispositivos)
        # a las que no contesten por LAN, se les pide el estado una vez por la nube
        QTimer.singleShot(5000, self.estado_por_nube)
        self.pintar_estado()

    # --- hilos ----------------------------------------------------------------

    def en_hilo(self, fn, luego=None, al_fallar=None) -> None:
        def correr():
            try:
                r = fn()
            except ErrorNube as e:
                msg = str(e)
                self.puente.hecho.emit(lambda: al_fallar(msg) if al_fallar
                                       else self.aviso(f"La nube de Govee: {msg}"))
                return
            if luego:
                self.puente.hecho.emit(lambda: luego(r))
        self.hilos.submit(correr)

    def nube_hacer(self, luz: Luz, fn, hecho: str = "") -> None:
        if not self.nube:
            self.aviso("Falta la clave de la API de Govee (~/.config/govee-control/api_key)")
            return
        self.en_hilo(lambda: fn(self.nube), lambda _: hecho and self.aviso(hecho))

    def aviso(self, texto: str) -> None:
        self.ayuda.setText(texto)
        QTimer.singleShot(6000, lambda: self.ayuda.text() == texto and self.ayuda.setText(""))

    # --- luces ----------------------------------------------------------------

    def poner_tarjeta(self, luz: Luz) -> None:
        if luz.device in self.tarjetas:
            return
        self.vacio.hide()
        t = TarjetaLuz(self, luz)
        self.tarjetas[luz.device] = t
        orden = sorted(self.tarjetas.values(), key=lambda x: x.luz.titulo().lower())
        self.fila.insertWidget(orden.index(t), t, 1)
        if self.nube:
            self.en_hilo(lambda: self.nube.escenas(luz), t.poner_lista_escenas,
                         lambda e: t.poner_lista_escenas(None, f"Sin escenas ({e})"))
        else:
            t.poner_lista_escenas(None, "Hace falta la clave de la API")
        self.view.set_block_size()

    def mandar(self, luz: Luz, que: str, valor) -> None:
        """Por LAN si contesta; si no, por la nube."""
        if luz.en_lan and self.lan:
            getattr(self.lan, que)(luz.ip, valor)
        elif self.nube:
            self.en_hilo(lambda: getattr(self.nube, que)(luz, valor))
        else:
            self.aviso(f"{luz.titulo()} no contesta por la red y no hay clave de la API")

    def todas(self, si: bool) -> None:
        for t in self.tarjetas.values():
            t.power.setChecked(si)
            t.al_power(si)

    def buscar(self) -> None:
        if self.lan:
            self.lan.buscar([l.ip for l in self.luces.values() if l.ip])

    def pedir_estado(self) -> None:
        if self.lan:
            for l in self.luces.values():
                if l.ip:
                    self.lan.estado(l.ip)
        for t in self.tarjetas.values():
            t.actualizar()
        self.pintar_estado()

    def estado_por_nube(self) -> None:
        if not self.nube:
            return
        for luz in self.luces.values():
            if not luz.en_lan and luz.sku:
                self.en_hilo(lambda l=luz: self.nube.estado(l),
                             lambda e, l=luz: self.de_nube_estado(l, e))

    def pintar_estado(self) -> None:
        if not self.lan:
            self.status.setText(f"La LAN no va: {self.error_lan}")
            return
        n = sum(l.en_lan for l in self.luces.values())
        total = len(self.luces)
        nube = "con nube" if self.nube else "sin nube (falta la clave)"
        self.status.setText(f"{n} de {total} por LAN · {nube}" if total else
                            f"Buscando… · {nube}")

    # --- lo que llega ----------------------------------------------------------

    def de_lan(self, ip: str, msg: dict) -> None:
        cmd, data = msg.get("cmd"), msg.get("data", {})
        if cmd == "scan":
            dev = data.get("device")
            if not dev:
                return
            luz = self.luces.get(dev)
            nueva = luz is None
            if nueva:
                luz = self.luces[dev] = Luz(device=dev)
            cambio = nueva or luz.ip != data.get("ip", ip) or luz.sku != data.get("sku", luz.sku)
            luz.ip = data.get("ip", ip)
            luz.sku = data.get("sku", luz.sku)
            luz.visto_lan = time.time()
            self.poner_tarjeta(luz)
            self.lan.estado(luz.ip)
            if cambio:
                govee.guardar_cache(self.luces)
        elif cmd == "devStatus":
            luz = next((l for l in self.luces.values() if l.ip == ip), None)
            if luz is None:
                return
            luz.visto_lan = time.time()
            luz.encendida = bool(data.get("onOff"))
            luz.brillo = data.get("brightness") or luz.brillo
            c = data.get("color") or {}
            luz.kelvin = data.get("colorTemInKelvin") or 0
            if not luz.kelvin and c:
                luz.color = (c.get("r", 0), c.get("g", 0), c.get("b", 0))
            t = self.tarjetas.get(luz.device)
            if t:
                t.actualizar()
        self.pintar_estado()

    def de_nube_dispositivos(self, lista: list[dict]) -> None:
        for d in lista:
            dev = d.get("device")
            if not dev or d.get("type") != "devices.types.light":
                continue
            luz = self.luces.get(dev) or Luz(device=dev)
            self.luces[dev] = luz
            luz.sku = d.get("sku", luz.sku)
            luz.nombre = d.get("deviceName", luz.nombre)
            luz.capacidades = [c.get("instance") for c in d.get("capabilities", [])]
            self.poner_tarjeta(luz)
            self.tarjetas[dev].actualizar()
        govee.guardar_cache(self.luces)
        self.pintar_estado()

    def de_nube_estado(self, luz: Luz, e: dict) -> None:
        if luz.en_lan:
            return
        if e.get("powerSwitch") is not None:
            luz.encendida = bool(e["powerSwitch"])
        luz.brillo = e.get("brightness") or luz.brillo
        luz.kelvin = e.get("colorTemperatureK") or 0
        rgb = e.get("colorRgb")
        if isinstance(rgb, int) and not luz.kelvin:
            luz.color = ((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255)
        t = self.tarjetas.get(luz.device)
        if t:
            t.actualizar()

    def closeEvent(self, ev) -> None:
        self.ajustes.setValue("geometria", self.saveGeometry())
        if self.sincro:
            self.sincro.parar_todo()   # que no se queden en modo razer
        if self.lan:
            self.lan.cerrar()
        self.hilos.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(ev)
