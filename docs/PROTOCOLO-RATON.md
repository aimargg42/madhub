# Protocolo del MadMouse Neo

Documentación no oficial. La referencia es [`madhub/protocol.py`](../madhub/protocol.py); los ejemplos
están en [`tests/test_protocol.py`](../tests/test_protocol.py).

## Conexión

| | |
| --- | --- |
| VID | `04F3` |
| PID | `026E` por cable, `026F` con el receptor de 2,4 GHz |
| Telemetría | página `000A`, primera colección (Col04): Input Report 4 |
| Órdenes | página `000A`, segunda colección (Col05): Feature Report 6 |

## Paquete

32 bytes. El byte 0 es el Report ID, `06`. En esta tabla, las posiciones cuentan desde el siguiente:

| Posición | Contenido |
| --- | --- |
| 0 | Función |
| 1 | Número de secuencia |
| 2 | Tipo, casi siempre `01` |
| 3 | Suma de comprobación |
| 4… | Datos, y relleno `FF` o `00` según la función |

La suma es `(6 + todos los demás bytes de datos) & 0xFF`, relleno incluido. Se calcula sin ella y luego
se inserta.

Tras enviar, se espera unos 60 ms y se lee el Feature Report 6: si su byte 1 es `01`, el ratón lo ha
aceptado. Si no, se reintenta.

## Funciones

| Función | Qué hace | Datos, a partir de la posición 4 |
| --- | --- | --- |
| `01` | Botones | 6 × 3 bytes. «Retroceder» va antes que «avanzar» |
| `02` | DPI | Nivel activo, máscara de niveles y 8 × 2 bytes (byte bajo primero) |
| `03` | Colores de los niveles | 8 × RGB |
| `04` | Tasa de sondeo | `08` 125, `04` 250, `02` 500, `01` 1000, `11` 2000, `12` 4000, `14` 8000 Hz |
| `05` | Altura de despegue | `01` o `02` mm |
| `06` | Luz | `FF`, modo, brillo × 16 + velocidad, dirección, RGB |
| `07` | Suspensión | Minutos, `01`, `00` |
| `08` | Sensor | Corrección de ángulo, sincronización, ondulación |
| `0F` | **Reinicio de fábrica** | |
| `10` | Escribir macro | Ver abajo |
| `11` | **Borrar macros** | `FF` |

- **DPI:** el valor es `DPI / 50 − 1` en el sensor de este ratón; otros usan 100. Se envía un paquete por
  eje, con tipo `02` para X y `12` para Y, dejando 0,4 s entre ellos.
- **Modos de luz:** 0 apagado, 1 fijo, 2 flujo arcoíris, 3 respiración, 4 neón, 5 carrusel, 6 arcoíris
  fijo, 7 onda arcoíris.
- **Botones:** los códigos están en [`madhub/keys.py`](../madhub/keys.py).

## Macros

Tres bytes por acción: `[tipo y 4 bits altos de la espera] [8 bits bajos] [valor]`. La espera, en
milisegundos, es la de **después** de la acción, con un máximo de 4095.

| Tipo | Acción |
| --- | --- |
| `1x` | Botón del ratón |
| `2x` | Modificador (Ctrl, Mayús, Alt, Win) |
| `3x` | Tecla, con su código HID |
| `4x`, `5x` | Mover en X o en Y |
| `6x` | Rueda |
| `+80` | Soltar, en vez de pulsar |

Se parte en bloques de 25 bytes, hasta 15 bloques (125 acciones). Cada paquete lleva
`índice × 16 + total`, `1 + longitud` y el número de botón, y no el tipo `01` habitual. Antes de grabar
hay que borrar las anteriores con `11`.

## Telemetría (Input Report 4)

Aquí las posiciones cuentan el Report ID como byte 0.

| Byte | Contenido |
| --- | --- |
| 1 | Conectado |
| 2 | Nivel de DPI activo |
| 3 | Tasa de sondeo |
| 4 | Batería, en % |
| 5 | 1 cargando, 2 completa |
| 6 | Modo de luz |
| 8 | Tasa máxima |
| 9 | Modelo de sensor |

Por 2,4 GHz solo la envía con actividad: hay que moverlo. A veces da un 0 % falso, que la app ignora.
**No hay forma conocida de leer botones, macros ni la tabla de DPI.**
