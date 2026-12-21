# Govee Control

Panel para Linux de las **luces Govee**. Govee solo hace su programa de escritorio
(Govee Desktop) para Windows, y no hay versión para Linux.

No es una copia de Govee Desktop ni usa nada suyo. Habla con las luces por la
**API LAN** que publica Govee (UDP, dentro de casa, sin cuenta) y, para lo que la LAN
no tiene, por la **API en la nube** de Govee, con tu propia clave.

## Qué hace

- Encuentra las luces de la red solo.
- **Encender y apagar**, **brillo**, **color** (muestras y selector) y **blancos** de
  2000 a 9000 K, al momento por la LAN.
- **Escenas** de la app de Govee (por la nube).
- **DreamView**, cada barra por separado y el degradado, en los modelos que lo tienen
  (por la nube).
- **Sincronizar con la pantalla**: los colores de los bordes, en tiempo real, por la
  LAN (captura por PipeWire; en KDE pide qué pantalla compartir).
- Si una luz no contesta por la LAN, la maneja por la nube.
- Aspecto oscuro inspirado en un DAW; la ventana se escala entera.

Probado con las barras **H6046** y **H6047**.

```bash
./govee-control        # o: python3 -m govcontrol
./instalar-lanzador.sh # lanzador en el menú y en el escritorio
```

Requiere Python 3 y PySide6.

## Antes de usarlo

1. En la app de Govee del móvil, en los ajustes de **cada** luz, activa **LAN Control**.
   Viene apagado.
2. Si tienes cortafuegos, deja entrar UDP al puerto **4002** desde tu red, por ejemplo:
   `sudo ufw allow from 192.168.1.0/24 to any port 4002 proto udp`
3. Para las escenas y lo demás de la nube, pide una clave de API en la app (Perfil →
   ajustes → Apply for API Key; llega por correo) y guárdala en
   `~/.config/govee-control/api_key`. Sin clave funciona todo lo de la LAN.

Lo que se ha averiguado está en [NOTAS.md](NOTAS.md).

## Licencia

GPL-3.0-or-later. No es un producto de Govee ni está relacionado con Govee.
