# Notas: luces Govee desde Linux

## Las luces de Javier (2026-12-21)

| Nombre en la app | Modelo | Wi-Fi |
| --- | --- | --- |
| Estudio Javi | H6047 | 2.06.02 |
| Luz Salón Tv | H6046 | 2.06.02 |

Las dos: 15 segmentos (0-14) por la nube, color, blancos de 2000 a 9000 K, escenas
(76 la H6046, 65 la H6047), modo música, DIY y snapshots. La H6047 tiene además
`dreamViewToggle`, `leftLightToggle` y `rightLightToggle`.

## Govee Desktop no se puede portar

`terceros/GoveeDesktop2.40.80.exe` es .NET autocontenido con WPF y WinForms, y captura
la pantalla con SharpDX (DXGI). Sin fuentes. En Wine, WPF va regular y la captura
DXGI casi seguro que no. Por eso el panel es propio.

## API LAN

- Hay que activar **LAN Control** en la app, en cada luz. La H6047 lo tenía apagado,
  y hasta activarlo no contestaba ni con reinicio.
- Buscar: `{"msg":{"cmd":"scan","data":{"account_topic":"reserve"}}}` al
  239.255.255.250:4001. Responden al **4002** del que pregunta (hay que dejarlo
  entrar en ufw).
- **En esta red el multicast solo no las encuentra**; preguntando el `scan` IP por IP
  (unicast al 4001 de toda la /24) sí. El panel hace las dos cosas.
- Órdenes al 4003 de la luz: `turn` (`value` 0/1), `brightness` (1-100),
  `colorwc` (`color` r/g/b y `colorTemInKelvin`; con kelvin ≠ 0 manda el blanco),
  `devStatus` (contesta `onOff`, `brightness`, `color`, `colorTemInKelvin`).
  Solo `scan` y `devStatus` contestan.
- Probado: `brightness` 60 y vuelta a 100 en la H6047, confirmado con `devStatus`.

## API en la nube

- `https://openapi.api.govee.com/router/api/v1`, cabecera `Govee-API-Key`.
- `GET /user/devices`: modelos, nombres y capacidades.
- `POST /device/state`, `/device/scenes`, `/device/control` con
  `{"requestId", "payload": {"sku", "device", ...}}`.
- Los interruptores (`dreamViewToggle`…) no devuelven su estado en `/device/state`
  (sale vacío): el panel no sabe si están puestos.
- Tiene límite de peticiones; el estado se lee por LAN cada 3 s y por la nube solo
  una vez, para las luces que no contesten por LAN.
- La clave de Javier está en `~/.config/govee/api_key` (fuera del repo; el panel
  mira también `~/.config/govee-control/api_key`).

## Modo «razer»: colores por segmentos en tiempo real

No lo documenta Govee; formato sacado del controlador de Govee de OpenRGB
(`Controllers/GoveeController/GoveeController.cpp`, GPL). Va en
`{"msg":{"cmd":"razer","data":{"pt":"<base64>"}}}` al 4003. Al final de cada paquete,
el XOR de todos los bytes anteriores.

- Activar `BB 00 01 B1 01 0A` (`uwABsQEK`), desactivar `BB 00 01 B1 00 0B` (`uwABsQAL`).
- Fotograma: `BB`, largo en 2 bytes (2 + 3N), `B0`, degradado (0/1), N, N × (R G B), XOR.
- `{"cmd":"status"}` contesta `pt` = `BB 00 01 B2 <0|1> XOR`: si el modo está puesto.
- **Probado en la H6047 el 2026-12-21**: con la luz apagada se activa (status pasa a
  `B2 01`) pero no se ve nada: hay que encenderla. Encendida, con N = 20, el arcoíris
  salió en las dos barras y un punto recorrió las 20 posiciones (lo vio Javier). Al
  desactivar y mandar `colorwc` + `brightness` vuelve a como estaba.
- Falta saber el orden exacto: qué posiciones caen en cada barra y si empiezan abajo.
  Por eso el panel tiene «Laterales cruzados» e «Invertir».

## Sincronizar con la pantalla

- `QScreenCapture` de Qt 6.12: en Wayland (KDE) va por el portal y PipeWire. El
  diálogo de KDE pide la pantalla al empezar.
- Prueba del 2026-12-21 en la H6047: 1920 × 1080, 231 fotogramas en 25 s (9 por
  segundo). La captura solo manda fotogramas cuando algo cambia en pantalla; con la
  pantalla quieta se repite el último cada 0,5 s.
- Miniatura de 64 × 36; bordes laterales (1/6 del ancho) de abajo arriba; un poco más
  de saturación y suavizado 0,45 entre fotogramas.

## Pendiente

- Confirmar el orden de los segmentos en las barras (laterales, cruzado, invertir).
- Que no pida la pantalla cada vez (token del portal; Qt no lo guarda).
- Bandeja del sistema y autoarranque, como KA6-Control.
- Color por segmentos en el panel.
