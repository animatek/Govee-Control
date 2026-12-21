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

## Pendiente

- Sincronizar con la pantalla desde Linux: captura por PipeWire y colores por
  segmentos por la LAN (el comando `razer`/`ptReal` no documentado; por estudiar).
- Bandeja del sistema y autoarranque, como KA6-Control.
- Color por segmentos en el panel.
