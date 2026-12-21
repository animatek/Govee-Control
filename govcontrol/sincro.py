"""Sincronizar las luces con la pantalla: captura por PipeWire y colores por segmentos por LAN.

La captura es `QScreenCapture` de Qt Multimedia: en Wayland pasa por el portal
(xdg-desktop-portal, que en KDE pregunta qué pantalla compartir) y llega por PipeWire.
Cada fotograma se reduce a una miniatura, se sacan los colores de los bordes y se mandan
con el modo «razer» de la API LAN (ver NOTAS.md).
"""
from __future__ import annotations

import time

import numpy as np
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QMediaCaptureSession, QScreenCapture, QVideoSink

from .govee import Lan, Luz

MINI_W, MINI_H = 64, 36    # la miniatura de la que se sacan los colores
FPS = 30                   # máximo de fotogramas por segundo que se mandan
REENVIO_MS = 500           # con la pantalla quieta no llegan fotogramas: se repite el último

# Cómo se reparten los colores; «cruzado» por si la barra izquierda resulta ser la segunda
DISPOSICIONES = [
    ("laterales", "Bordes laterales"),
    ("cruzado", "Laterales cruzados"),
    ("arriba", "Borde de arriba"),
    ("media", "Toda la pantalla"),
]


def remuestrear(cols: np.ndarray, n: int) -> np.ndarray:
    """De m colores a n, interpolando."""
    m = len(cols)
    if m == n:
        return cols
    x = np.linspace(0, m - 1, n)
    i = np.floor(x).astype(int)
    j = np.minimum(i + 1, m - 1)
    f = (x - i)[:, None]
    return cols[i] * (1 - f) + cols[j] * f


def colores(img: np.ndarray, modo: str, n: int, invertir: bool) -> np.ndarray:
    """img: (alto, ancho, 3) float. Devuelve n colores (float 0-255).
    En «laterales», la primera mitad es el borde izquierdo de abajo arriba y la segunda
    el derecho de abajo arriba (cada barra empieza por su base)."""
    h, w, _ = img.shape
    banda = max(1, w // 6)
    if modo in ("laterales", "cruzado"):
        mitad = n // 2
        izq = img[::-1, :banda].mean(axis=1)            # de abajo arriba
        der = img[::-1, w - banda:].mean(axis=1)
        a, b = remuestrear(izq, mitad), remuestrear(der, n - mitad)
        if invertir:
            a, b = a[::-1], b[::-1]
        return np.concatenate([b, a] if modo == "cruzado" else [a, b])
    if modo == "arriba":
        arriba = img[: max(1, h // 5)].mean(axis=0)
        c = remuestrear(arriba, n)
        return c[::-1] if invertir else c
    media = img.reshape(-1, 3).mean(axis=0)
    return np.tile(media, (n, 1))


def realzar(c: np.ndarray, saturacion: float = 1.35) -> np.ndarray:
    """Las barras dan colores lavados con la media de la pantalla: un poco más de
    saturación, y los casi negros a negro para que no quede un gris sucio."""
    gris = c.mean(axis=1, keepdims=True)
    c = gris + (c - gris) * saturacion
    c[c.max(axis=1) < 12] = 0
    return np.clip(c, 0, 255)


class Sincro(QObject):
    """Una captura compartida por todas las luces que estén sincronizando."""
    cambio = Signal(str)          # texto de estado para la interfaz

    def __init__(self, lan: Lan, parent=None):
        super().__init__(parent)
        self.lan = lan
        self.luces: dict[str, dict] = {}   # device -> {luz, modo, n, invertir, previo, ultimo}
        self.suavizado = 0.45              # 0 = sin suavizar, cerca de 1 = muy lento
        self.captura = QScreenCapture(self)
        self.sesion = QMediaCaptureSession(self)
        self.sink = QVideoSink(self)
        self.sesion.setScreenCapture(self.captura)
        self.sesion.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.fotograma)
        self.captura.errorOccurred.connect(lambda _e, txt: self.cambio.emit(f"Captura: {txt}"))
        self._ultimo_envio = 0.0
        self._fotogramas = 0
        self.reenvio = QTimer(self, interval=REENVIO_MS)
        self.reenvio.timeout.connect(self.repetir)

    @property
    def activa(self) -> bool:
        return bool(self.luces)

    def empezar(self, luz: Luz, modo: str, n: int, invertir: bool) -> None:
        self.lan.razer_activar(luz.ip, True)
        self.luces[luz.device] = {"luz": luz, "modo": modo, "n": n, "invertir": invertir,
                                  "previo": (luz.color, luz.kelvin, luz.brillo, luz.encendida),
                                  "ultimo": None}
        if not luz.encendida:
            self.lan.encender(luz.ip, True)
        if not self.captura.isActive():
            self._fotogramas = 0
            self.captura.setActive(True)
            self.reenvio.start()
            self.cambio.emit("Pidiendo la pantalla…")

    def ajustar(self, luz: Luz, **cambios) -> None:
        if luz.device in self.luces:
            self.luces[luz.device].update(cambios)

    def parar(self, luz: Luz) -> None:
        d = self.luces.pop(luz.device, None)
        if d is None:
            return
        self.lan.razer_activar(luz.ip, False)
        color, kelvin, brillo, encendida = d["previo"]
        # vuelve como estaba
        if kelvin:
            self.lan.temperatura(luz.ip, kelvin)
        elif color:
            self.lan.color(luz.ip, color)
        if brillo:
            self.lan.brillo(luz.ip, brillo)
        if encendida is False:
            self.lan.encender(luz.ip, False)
        if not self.luces:
            self.captura.setActive(False)
            self.reenvio.stop()
            self.cambio.emit("")

    def parar_todo(self) -> None:
        for d in list(self.luces.values()):
            self.parar(d["luz"])

    # --- fotogramas -----------------------------------------------------------

    def fotograma(self, frame) -> None:
        ahora = time.monotonic()
        if ahora - self._ultimo_envio < 1 / FPS or not self.luces:
            return
        img = frame.toImage()
        if img.isNull():
            return
        self._ultimo_envio = ahora
        self._fotogramas += 1
        if self._fotogramas == 1:
            self.cambio.emit(f"Sincronizando ({img.width()} × {img.height()})")
        mini = img.scaled(MINI_W, MINI_H, Qt.IgnoreAspectRatio, Qt.SmoothTransformation) \
                  .convertToFormat(QImage.Format_RGB888)
        bpl = mini.bytesPerLine()
        arr = np.frombuffer(mini.constBits(), np.uint8, count=bpl * MINI_H) \
                .reshape(MINI_H, bpl)[:, :MINI_W * 3].reshape(MINI_H, MINI_W, 3).astype(np.float32)
        for d in self.luces.values():
            nuevo = realzar(colores(arr, d["modo"], d["n"], d["invertir"]))
            if d["ultimo"] is not None and len(d["ultimo"]) == len(nuevo):
                nuevo = d["ultimo"] * self.suavizado + nuevo * (1 - self.suavizado)
            d["ultimo"] = nuevo
            self.mandar(d)

    def repetir(self) -> None:
        """La captura solo manda fotogramas cuando algo cambia; las barras, si no reciben
        nada, podrían salir del modo: se repite el último."""
        if time.monotonic() - self._ultimo_envio < REENVIO_MS / 1000:
            return
        for d in self.luces.values():
            if d["ultimo"] is not None:
                self.mandar(d)

    def mandar(self, d: dict) -> None:
        cols = [tuple(int(x) for x in c) for c in d["ultimo"]]
        self.lan.razer(d["luz"].ip, cols)
