"""Hablar con las luces Govee: la API LAN (UDP, en casa) y la API en la nube (HTTPS).

LAN (documentada por Govee, hay que activar «LAN Control» en la app):
  - buscar: «scan» al multicast 239.255.255.250:4001; responden al 4002.
  - órdenes: JSON al 4003 de cada luz. Solo «scan» y «devStatus» contestan.
Nube: https://openapi.api.govee.com/router/api/v1, con la cabecera Govee-API-Key.
Detalles y lo probado, en NOTAS.md.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path

CONFIG = Path.home() / ".config" / "govee-control"
CLAVES = (CONFIG / "api_key", Path.home() / ".config" / "govee" / "api_key")
CACHE = CONFIG / "dispositivos.json"

MULTICAST = ("239.255.255.250", 4001)
PUERTO_ORDEN = 4003
PUERTO_RESPUESTA = 4002
NUBE = "https://openapi.api.govee.com/router/api/v1"


@dataclass
class Luz:
    device: str                 # identificador de Govee (8 bytes en hex con «:»)
    sku: str = ""               # modelo, p. ej. H6046
    nombre: str = ""            # el de la app de Govee
    ip: str = ""                # si responde por LAN
    visto_lan: float = 0.0      # última respuesta por LAN (time.time)
    capacidades: list[str] = field(default_factory=list)   # instancias de la nube
    encendida: bool | None = None
    brillo: int | None = None
    color: tuple[int, int, int] | None = None
    kelvin: int = 0

    @property
    def en_lan(self) -> bool:
        return bool(self.ip) and time.time() - self.visto_lan < 15

    def titulo(self) -> str:
        return self.nombre or self.sku or self.device


# --- configuración ----------------------------------------------------------

def clave_api() -> str:
    for p in CLAVES:
        try:
            k = p.read_text().strip()
        except OSError:
            continue
        if k:
            return k
    return ""


def leer_cache() -> dict[str, Luz]:
    try:
        datos = json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return {}
    luces = {}
    for d in datos:
        luz = Luz(device=d["device"], sku=d.get("sku", ""), nombre=d.get("nombre", ""),
                  ip=d.get("ip", ""), capacidades=d.get("capacidades", []))
        luces[luz.device] = luz
    return luces


def guardar_cache(luces: dict[str, Luz]) -> None:
    CONFIG.mkdir(parents=True, exist_ok=True)
    datos = [{"device": l.device, "sku": l.sku, "nombre": l.nombre, "ip": l.ip,
              "capacidades": l.capacidades} for l in luces.values()]
    CACHE.write_text(json.dumps(datos, ensure_ascii=False, indent=1))


def redes_locales() -> list[ipaddress.IPv4Network]:
    """Las redes /24 de las interfaces con IPv4 (sin docker ni puentes virtuales)."""
    r = subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"],
                       capture_output=True, text=True)
    redes = []
    for linea in r.stdout.splitlines():
        partes = linea.split()
        nombre, cidr = partes[1], partes[3]
        if nombre.startswith(("docker", "br-", "virbr", "veth", "tun", "wg")):
            continue
        iface = ipaddress.IPv4Interface(cidr)
        red = iface.network if iface.network.prefixlen >= 24 else \
            ipaddress.IPv4Network(f"{iface.ip}/24", strict=False)
        if red not in redes:
            redes.append(red)
    return redes


# --- LAN --------------------------------------------------------------------

class Lan:
    """Socket de respuestas en el 4002 y envío de órdenes. `al_recibir(ip, msg)` se llama
    desde un hilo propio: quien lo use tiene que pasarlo al hilo de la interfaz."""

    def __init__(self, al_recibir):
        self.al_recibir = al_recibir
        self.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.rx.bind(("", PUERTO_RESPUESTA))
        self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.tx.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        self._vivo = True
        threading.Thread(target=self._escuchar, daemon=True).start()

    def _escuchar(self) -> None:
        self.rx.settimeout(1.0)
        while self._vivo:
            try:
                datos, (ip, _) = self.rx.recvfrom(8192)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                msg = json.loads(datos.decode())["msg"]
            except (ValueError, KeyError, UnicodeDecodeError):
                continue
            self.al_recibir(ip, msg)

    def cerrar(self) -> None:
        self._vivo = False
        self.rx.close()
        self.tx.close()

    def _enviar(self, destino: tuple[str, int], cmd: str, data: dict) -> None:
        try:
            self.tx.sendto(json.dumps({"msg": {"cmd": cmd, "data": data}}).encode(), destino)
        except OSError:
            pass

    def buscar(self, conocidas: list[str] = ()) -> None:
        """Multicast, y además una a una por la red local: en casa de Javier el multicast
        solo no las encuentra (2026-12-21)."""
        scan = {"account_topic": "reserve"}
        self._enviar(MULTICAST, "scan", scan)
        for ip in conocidas:
            self._enviar((ip, MULTICAST[1]), "scan", scan)

        def barrido():
            for red in redes_locales():
                self._enviar((str(red.broadcast_address), MULTICAST[1]), "scan", scan)
                for ip in red.hosts():
                    self._enviar((str(ip), MULTICAST[1]), "scan", scan)
        threading.Thread(target=barrido, daemon=True).start()

    def estado(self, ip: str) -> None:
        self._enviar((ip, PUERTO_ORDEN), "devStatus", {})

    def encender(self, ip: str, si: bool) -> None:
        self._enviar((ip, PUERTO_ORDEN), "turn", {"value": 1 if si else 0})

    def brillo(self, ip: str, valor: int) -> None:
        self._enviar((ip, PUERTO_ORDEN), "brightness", {"value": max(1, min(100, valor))})

    def color(self, ip: str, rgb: tuple[int, int, int]) -> None:
        r, g, b = rgb
        self._enviar((ip, PUERTO_ORDEN), "colorwc",
                     {"color": {"r": r, "g": g, "b": b}, "colorTemInKelvin": 0})

    def temperatura(self, ip: str, kelvin: int) -> None:
        self._enviar((ip, PUERTO_ORDEN), "colorwc",
                     {"color": {"r": 0, "g": 0, "b": 0}, "colorTemInKelvin": kelvin})

    # Modo «razer» (no documentado por Govee; formato de OpenRGB, probado en la H6047
    # el 2026-12-21): colores por segmentos en tiempo real. Ver NOTAS.md.
    @staticmethod
    def _pt(datos: list[int]) -> str:
        xor = 0
        for b in datos:
            xor ^= b
        return base64.b64encode(bytes(datos + [xor])).decode()

    def razer_activar(self, ip: str, si: bool) -> None:
        self._enviar((ip, PUERTO_ORDEN), "razer",
                     {"pt": self._pt([0xBB, 0x00, 0x01, 0xB1, 1 if si else 0])})

    def razer(self, ip: str, colores: list[tuple[int, int, int]], degradado: bool = False) -> None:
        n = min(len(colores), 255)
        largo = 2 + 3 * n
        datos = [0xBB, largo >> 8, largo & 0xFF, 0xB0, 1 if degradado else 0, n]
        for r, g, b in colores[:n]:
            datos += [r & 0xFF, g & 0xFF, b & 0xFF]
        self._enviar((ip, PUERTO_ORDEN), "razer", {"pt": self._pt(datos)})


# --- Nube -------------------------------------------------------------------

class ErrorNube(Exception):
    pass


class Nube:
    """API en la nube. Todo bloquea: llamarlo fuera del hilo de la interfaz.
    Tiene límite de peticiones (unas 10.000 al día por cuenta), así que el panel no
    pregunta el estado por aquí cada pocos segundos: eso va por la LAN."""

    def __init__(self, clave: str):
        self.clave = clave

    def _peticion(self, ruta: str, cuerpo: dict | None = None) -> dict:
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(NUBE + ruta, data=datos,
                                     method="POST" if datos else "GET")
        req.add_header("Govee-API-Key", self.clave)
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                resp = json.load(r)
        except urllib.error.HTTPError as e:
            raise ErrorNube(f"HTTP {e.code}") from e
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            raise ErrorNube(str(e)) from e
        if resp.get("code") != 200:
            raise ErrorNube(resp.get("msg") or resp.get("message") or str(resp.get("code")))
        return resp

    def _carga(self, luz: Luz, extra: dict | None = None) -> dict:
        p = {"sku": luz.sku, "device": luz.device}
        if extra:
            p.update(extra)
        return {"requestId": str(uuid.uuid4()), "payload": p}

    def dispositivos(self) -> list[dict]:
        return self._peticion("/user/devices").get("data", [])

    def estado(self, luz: Luz) -> dict:
        resp = self._peticion("/device/state", self._carga(luz))
        return {c["instance"]: c.get("state", {}).get("value")
                for c in resp.get("payload", {}).get("capabilities", [])}

    def escenas(self, luz: Luz) -> list[tuple[str, dict]]:
        """[(nombre, valor)] de las escenas de la app; el valor va tal cual a `control`."""
        resp = self._peticion("/device/scenes", self._carga(luz))
        fuera = []
        for c in resp.get("payload", {}).get("capabilities", []):
            for o in c.get("parameters", {}).get("options", []):
                fuera.append((o["name"], o["value"]))
        return fuera

    def control(self, luz: Luz, tipo: str, instancia: str, valor) -> None:
        self._peticion("/device/control", self._carga(
            luz, {"capability": {"type": "devices.capabilities." + tipo,
                                 "instance": instancia, "value": valor}}))

    # atajos
    def encender(self, luz: Luz, si: bool) -> None:
        self.control(luz, "on_off", "powerSwitch", 1 if si else 0)

    def brillo(self, luz: Luz, valor: int) -> None:
        self.control(luz, "range", "brightness", max(1, min(100, valor)))

    def color(self, luz: Luz, rgb: tuple[int, int, int]) -> None:
        r, g, b = rgb
        self.control(luz, "color_setting", "colorRgb", (r << 16) | (g << 8) | b)

    def temperatura(self, luz: Luz, kelvin: int) -> None:
        self.control(luz, "color_setting", "colorTemperatureK", kelvin)

    def escena(self, luz: Luz, valor: dict) -> None:
        self.control(luz, "dynamic_scene", "lightScene", valor)

    def interruptor(self, luz: Luz, instancia: str, si: bool) -> None:
        """dreamViewToggle, gradientToggle, leftLightToggle, rightLightToggle."""
        self.control(luz, "toggle", instancia, 1 if si else 0)
