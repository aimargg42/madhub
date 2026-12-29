# Qué se ha probado

A 29 de diciembre de 2026, con la 0.3.3. Hay tres niveles, y no valen lo mismo:

- **Real:** una persona lo vio en sus dispositivos. Un ratón, un teclado y un PC con Windows.
- **Wine:** el `.exe` en un Windows emulado, sin dispositivos reales.
- **Simulado:** pruebas automáticas con un ratón y un teclado de mentira.

## Ratón

| Función | Nivel | Detalle |
| --- | --- | --- |
| DPI en los dos ejes | Real | 100, 3000 y 20 000 DPI, notando el cambio del cursor |
| Color de los niveles, modos de luz | Real | Con el programa previo |
| Batería, nivel activo | Real | Por cable y 2,4 GHz |
| Uso general de la app con ventana | Real | «Funciona a las mil maravillas», sin detallar funciones |
| Botones, macros, sondeo, despegue, suspensión, sensor, reinicio | Simulado | Paquetes iguales a los de la web oficial. Sin confirmación real una a una |
| Espera tras mover el cursor en una macro | Simulado | La web la pierde; aquí se conserva |

## Teclado

| Función | Nivel | Detalle |
| --- | --- | --- |
| Consulta de estado | Real | Responde con su VID y PID |
| Luz fija, efecto Flujo, color, brillo | Real | Rojo, azul, apagado y arcoíris |
| Los demás efectos | Simulado | Los nombres vienen de otro teclado |
| Color por tecla | Real | Ninguna tecla apagada |
| «Ajustar teclas» | Real | Localizó Esc, Inicio y «<» |
| Cambio de teclas | Real | Bloq Mayús y una flecha escribiendo «a», y Bloq Mayús restablecida |
| Multimedia | Real | Funciona en la 0.2.3; falló en las anteriores |
| Macros en una tecla | Real | Probada con la 0.2.3; sin comprobar dentro de juegos |

## Puntería

| Función | Nivel | Detalle |
| --- | --- | --- |
| Fluidez y lectura del ratón | Real | Con un prototipo: 60 imágenes por segundo a 60 Hz, ninguna tarde |
| Uso general de la sección | Real | «Funciona correctamente todo», con la 0.3.1, sin detallar funciones |
| Prueba completa, entrenar, comprobar giro | Wine | Con un jugador automático y tiempos acortados |
| Abrir en el monitor principal | Wine | Con el secundario a cada lado. El fallo de la 0.3.0 lo vio una persona |
| Cálculo | Simulado | Si no hay mejora posible, propone un cambio a cerca del 2 % de los jugadores simulados (al 10 % si todas las sensibilidades les van casi igual) |
| Que la recomendación mejore a personas reales | Sin probar | |
| Que el giro sea igual que en cada juego | Sin confirmar | Conversión contrastada con otros proyectos; en Fortnite, una persona notó el prototipo «un poco lento» |

## Bloqueo de dispositivos desconocidos

Antes de enviar un cambio tienen que coincidir todas estas cosas:

| | MadMouse Neo | KatBoard Neo |
| --- | --- | --- |
| VID:PID | `04F3:026E` o `04F3:026F` | `1A2C:B820` |
| Nombre USB | `MadMouse` | `USB Gaming Keyboard`, de `Shinetek Technology` |
| Interfaz | Página `000A`, dos colecciones | Página `FF02`, uso `0002` |
| Respuesta | Telemetría con sensor, sondeo y modo de luz conocidos | Estado con su propio VID y PID |

Si falla el nombre, no se abre el dispositivo para configurarlo. La respuesta se vuelve a comprobar cada
vez que se conecta. Para obtenerla, al ratón solo se le lee; al teclado se le envía la consulta de estado,
que no cambia nada, y solo si ya coincide todo lo demás.

| Prueba | Nivel | Detalle |
| --- | --- | --- |
| Nombres USB | Real | Leídos en Windows, por cable y 2,4 GHz |
| Ignorar un teclado de otra marca | Real | Con la 0.3.3: detecta los dispositivos al instante e ignora los genéricos |
| Volver a detectar el KatBoard al enchufarlo | Real | Con la 0.3.3 |
| Ratón por cable con esta comprobación | Sin confirmar | Con el receptor sí se ha usado |
| Rechazar dispositivos que comparten números | Simulado | Mismo VID y PID con otro nombre, otra telemetría u otra respuesta |

Un dispositivo de otra marca que copiara a la vez los números, el nombre y las respuestas no se
distinguiría.

## Aplicación

| Función | Nivel |
| --- | --- |
| Ventana, bandeja | Real |
| Arranque con Windows | Simulado o Wine; sin confirmar tras reiniciar un PC real |
| `compilar.bat` | Sin probar en un Windows real |

## Sin comprobar

- Si los cambios de tecla y los colores siguen al desenchufar el teclado.
- Macros del teclado dentro de juegos.
- Otros KatBoard, otras distribuciones de teclas y otras unidades del mismo modelo.

## Pruebas automáticas

138 pruebas, todas correctas el 29 de diciembre de 2026 en Linux con Python 3.12:

```
python -m pytest
```

Comprueban, entre otras cosas:

- los paquetes del ratón, byte a byte, contra los que generó la web oficial;
- los del teclado, contra los que obedeció el teclado real;
- que conectar solo lee y nunca escribe;
- que nada se envía a un dispositivo que no se reconoce;
- que cambiar un DPI no pisa los demás;
- que lo cambiado sin conexión se envía al volver;
- que parar una macro suelta sus teclas;
- la ventana, la bandeja y el asistente de ajuste.

## Si lo pruebas

Abre una incidencia con el modelo exacto, el VID y PID, la distribución y qué viste. Puedes adjuntar la
salida de `herramientas/sondear_hid.py`, que no incluye números de serie ni rutas. Revisa `madhub.log`
antes de compartirlo.
