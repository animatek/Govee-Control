# Govee-Control

Panel para Linux de las **luces Govee** de Javier: dos barras, H6047 («Estudio Javi»)
y H6046 («Luz Salón Tv»). Govee Desktop solo existe para Windows. Empezado el
2026-12-21 (la carpeta se llamaba `Goove`). **Repo público:** `animatek/Govee-Control`
(desde el 2026-12-21, GPL-3.0): nada de Govee (ni Govee Desktop ni capturas), nada que
parezca oficial de Govee, y ni la clave, ni IPs ni identificadores de las luces.

## Lo que hay que saber antes de tocar nada

- **No se porta ni se copia Govee Desktop.** Está en `terceros/` solo para
  estudiarlo; `terceros/` no entra en Git. Nada que parezca oficial de Govee.
- **La clave de la API no entra en el repo ni en ningún mensaje.** Vive en
  `~/.config/govee/api_key` (permisos 600); el panel mira también
  `~/.config/govee-control/api_key`.
- **Lo que pueda ir por LAN va por LAN**: al momento y sin límite. La nube tiene
  límite de peticiones: nada de sondearla cada pocos segundos.
- **El multicast solo no encuentra las luces en esta red**: el `scan` se manda
  también IP por IP. No quitarlo.
- Las respuestas llegan al UDP 4002: está abierto en ufw desde la red de casa.
- Antes de usar un comando LAN nuevo, se prueba en una luz y se apunta en `NOTAS.md`
  qué hace. El modo «razer» (colores por segmentos) ya está probado.
- **Al cerrar o al parar la sincronización, hay que desactivar el modo razer** y
  devolver el color: si no, la luz se queda congelada en el último fotograma.

## Cómo se arranca

```bash
./govee-control        # o: python3 -m govcontrol
```

Python 3 + PySide6. Bloque de 1740 × 780 que se escala entero con la ventana
(`ScaledView`, como KA6-Control y Facecam-Control): la hoja de estilos y la letra van
al bloque. Una sola instancia (`QLocalServer` «govee-control»). Caché de luces en
`~/.config/govee-control/dispositivos.json`.

## Estructura

- `govcontrol/govee.py`: LAN (UDP: buscar, estado, órdenes) y nube (HTTPS).
- `govcontrol/sincro.py`: sincronizar con la pantalla (`QScreenCapture`, PipeWire por
  el portal) y mandar los colores por el modo «razer» de la LAN.
- `govcontrol/ui.py`: la ventana, una tarjeta por luz, paleta del tema Animatek de
  Bitwig (la de KA6-Control). La red y la nube van en hilos y vuelven por `Puente`.
- `NOTAS.md`: las luces, la API y lo probado.

## Lanzador

`./instalar-lanzador.sh` pone `govee-control.desktop` en el menú y el escritorio.
`/mnt/SPEED` es NTFS: marcar los scripts con `git update-index --chmod=+x` antes del commit.

## Changelog

Al terminar un cambio relevante, se apunta en el changelog compartido con
`cambios apuntar "Govee-Control" "<qué cambió, verificación, commit>" -a <agente>`.
Nunca editando el archivo a mano (se rompe el enlace).
