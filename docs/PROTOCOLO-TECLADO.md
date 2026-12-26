# Protocolo del KatBoard Neo

Documentación no oficial. El formato procede de
[kbm-driver](https://github.com/notneonworksout-maker/kbm-driver) (MIT), hecho para el EvoFox Ronin. La
referencia es [`madhub/kb_protocol.py`](../madhub/kb_protocol.py).

## Conexión

| | |
| --- | --- |
| VID:PID | `1A2C:B820` |
| Fabricante | Shinetek Technology, «USB Gaming Keyboard» |
| Canal | interfaz 0, página `FF02`, uso `0002` |
| Informes | 64 bytes de entrada y 64 de salida, sin Report ID |

hidapi pide un byte `00` delante al escribir, así que se envían 65.

## Paquete

`AA 55 CC 33`, la orden, sus datos y ceros hasta 64 bytes. No lleva suma de comprobación.

| Orden | Qué hace | Datos | En el KatBoard Neo |
| --- | --- | --- | --- |
| `04` | Cambiar tecla | capa `01`, tecla, destino (códigos HID) | Comprobado |
| `07` | Luz | efecto, brillo 0-4, velocidad 0-4, dirección, color | Comprobado |
| `0A` | Guardar los colores por tecla | | En uso; no se ha comprobado al desenchufar |
| `0B` | Empezar a enviar colores | | Comprobado |
| `0E` | Consultar estado | | Comprobado |
| `F6`-`FB` | Colores por tecla | 6 bloques de 54 bytes: 108 posiciones × RGB | Comprobado |

**No las envíes para probar.** En el Ronin son `08` reinicio de fábrica, `0F` borrar macros y `00`-`02`
macros, cuyo formato no conocemos. En el KatBoard no se han probado.

## Estado

Respuesta real, tras poner rojo fijo a brillo máximo:

```
aa55cc33 0e 640302 1a2c b820 0009 06 00 04 02 00 00…
         |         VID  PID       |  |  |  |  dirección
         orden                    |  |  |  velocidad
                                  |  |  brillo
                                  |  color
                                  efecto
```

- La posición de estos cinco datos se dedujo de las lecturas de un KatBoard Neo.
- Llega con retraso: la primera respuesta tras una orden suele ser la anterior.
- El brillo 0 apaga las teclas.

## Efectos y colores

Los números están en `EFFECTS`, en `kb_protocol.py`. En las pruebas guiadas solo se confirmaron a ojo el
6 (Fijo) y el 0 (Flujo); los demás nombres vienen del Ronin.

El color por tecla es el efecto `16` (22), pero el teclado informa de `14` (20).

Colores: 0 rojo, 1 verde, 2 azul, 3 amarillo, 4 magenta, 5 cian, 6 blanco, 7 multicolor.

## Posiciones de luz

Están en [`madhub/kb_layout.py`](../madhub/kb_layout.py). Respecto al Ronin cambian Esc (15), Inicio (31)
y «<» (104). De las 108, 39 no tienen tecla.

## Cambio de teclas

- Para devolver una tecla a su función, se envía ella misma como destino.
- El teclado no informa de los cambios.
- **Acepta destinos que después no envía**: ni multimedia (127-129, 181, 182 y 205) ni F13 a F16
  (104-107) llegaron a Windows. La tecla queda muda hasta que se restablece.
