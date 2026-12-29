# MadHub

Aplicación **no oficial** para Windows que configura el ratón **MadMouse Neo** y el teclado
**KatBoard Neo** de MadKat desde una sola ventana, con accesos rápidos en la bandeja.

> **Versión preliminar (0.3.3).** Funciona en el equipo donde se ha desarrollado, con un ratón y un
> teclado. No está hecha ni respaldada por MadKat. Úsala bajo tu responsabilidad.

*English summary: unofficial Windows app for the MadKat MadMouse Neo and KatBoard Neo. It documents both
HID protocols and [the process we followed](docs/PROCESO.md), so you can try it with other brands.*

![Color por tecla y cambio de teclas](docs/capturas/teclado.png)

## Por qué existe

El MadMouse solo se podía configurar desde una web y para el KatBoard Neo no encontramos ningún
programa oficial: todo se hace con teclas Fn. Queríamos una app de Windows que se quedara en la bandeja.

| Quiero… | Está en |
| --- | --- |
| Usar la app | [Instalación](#instalación) |
| Encontrar mi sensibilidad para apuntar | [Encontrar tu sensibilidad](#encontrar-tu-sensibilidad) |
| Hacer lo mismo con otro teclado o ratón | [docs/PROCESO.md](docs/PROCESO.md) |
| Ver los paquetes del ratón | [docs/PROTOCOLO-RATON.md](docs/PROTOCOLO-RATON.md) |
| Ver los paquetes del teclado | [docs/PROTOCOLO-TECLADO.md](docs/PROTOCOLO-TECLADO.md) |
| Saber qué está probado y qué no | [docs/PRUEBAS.md](docs/PRUEBAS.md) |
| Ver cómo ha evolucionado | [CAMBIOS.md](CAMBIOS.md) |

## Protección de otros dispositivos

**Novedad de la 0.3.3.** MadHub solo configura el MadMouse Neo y el KatBoard Neo. Los fabricantes de chips
reutilizan a veces los mismos números USB en productos de marcas distintas, y no sabemos qué harían
nuestras órdenes en un dispositivo que no sea de MadKat. Para protegerlos, antes de enviar un cambio
MadHub comprueba:

1. los números USB (VID y PID) y la interfaz de configuración;
2. el nombre USB, y en el teclado también el fabricante;
3. que responda como ese modelo, cada vez que se conecta.

Si algo no cuadra, muestra «No reconocido» y no le cambia nada. Además, el KatBoard se detecta antes al
volver a enchufarlo. Los detalles y las pruebas están en
[docs/PRUEBAS.md](docs/PRUEBAS.md#bloqueo-de-dispositivos-desconocidos).

## Funciones

**Ratón (MadMouse Neo, por cable o 2,4 GHz)**

- 6 botones: clics, combinaciones de teclas, disparo rápido, multimedia, DPI y macros.
- Macros de hasta 125 acciones: grabar, editar y repetir.
- 7 niveles de DPI, cada uno con su color.
- Tasa de sondeo de hasta 8000 Hz, altura de despegue, suspensión y ajustes del sensor.
- 8 modos de luz, contando el apagado.
- Perfiles, con importación y exportación en el formato de la web oficial.
- Batería en el icono de la bandeja.

**Teclado (KatBoard Neo, ISO en español)**

- 20 efectos, con color, brillo, velocidad y dirección cuando el efecto lo admite.
- Color por tecla, pintando sobre un dibujo del teclado.
- Cambio de la función de cualquier tecla menos Fn.
- Macros y funciones multimedia en cualquier tecla menos Fn. Las ejecuta la app.

**Puntería**

- Busca la sensibilidad con la que mejor apuntas en Fortnite, Valorant, CS2 o Apex: unos 10 minutos,
  a ciegas, y da un valor con su margen o te dice que sigas como estás.
- Aplica el resultado cambiando el DPI del ratón o te da el número para el juego.
- Dianas y seguimiento para entrenar.

Cómo se usa, paso a paso, en [Encontrar tu sensibilidad](#encontrar-tu-sensibilidad).

**Aplicación**

- Se minimiza a la bandeja y puede arrancar con Windows.

![Ajustes del ratón](docs/capturas/raton.png)

*Las capturas del ratón son de MadMouse, la app anterior; MadHub conserva esas páginas.*

## Instalación

1. Descarga el `.exe` de la [página de versiones](https://github.com/aimargg42/madhub/releases). No necesita instalación.
2. Cierra la web del ratón y cualquier otra app que lo controle.
3. Ábrelo. Windows puede avisar de que no conoce al autor, porque el programa no está firmado.
4. Si tenías el ratón personalizado, exporta el perfil en la web e impórtalo **antes de cambiar nada**.

## Encontrar tu sensibilidad

La sección «Puntería» sirve con cualquier ratón. Con un MadMouse, además, coge el DPI sola y puede cambiarlo.

**1. Pon tu ajuste de ahora.** Elige el juego y copia la sensibilidad tal como aparece en él. En Fortnite es
el porcentaje. Si no usas un MadMouse, escribe también el DPI.

![Sección Puntería: ajuste, prueba y entrenamiento](docs/capturas/punteria.png)

**2. Comprueba el giro** (recomendable la primera vez). En el juego, da una vuelta completa y marca en la
alfombrilla dónde empieza y dónde acaba el ratón. Después haz el mismo recorrido con «Comprobar giro…». Si
no coincide, MadHub te ofrece corregirlo.

**3. Haz la prueba.** Son unos 10 minutos a pantalla completa, en el monitor principal. Pasas por cinco
sensibilidades mezcladas, dos veces cada una, sin saber cuál es cada una:

- **Dianas** (izquierda): dispara a cada una en cuanto aparezca.
- **Seguimiento** (derecha): mantén la mira sobre la diana, que se pone verde cuando estás encima.

Puedes descansar entre bloques. Con Esc la dejas a medias, y la continúas mientras no cierres MadHub.

![Dianas a la izquierda y seguimiento a la derecha](docs/capturas/punteria-juego.png)

**4. Aplica el resultado.** Haz solo una de las dos cosas: poner el número en el juego, o cambiar el DPI del
ratón con el botón. Si ninguna sensibilidad es claramente mejor, te dirá que te quedes como estás.

![Resultado de ejemplo, con datos simulados](docs/capturas/punteria-resultado.png)

La franja amarilla es el margen: tu mejor valor está probablemente ahí dentro. Repite la prueba otro día para
afinar, porque los resultados del mismo juego se suman. Si una te ha salido mal, bórrala con «Borrar la última
prueba…».

**5. Entrena.** «Dianas» y «Seguimiento» son ejercicios de un minuto con tu sensibilidad. Guardan tu mejor
marca y no cambian la recomendación.

No mide la puntería con mira o zoom. La recomendación es una orientación: el cálculo se ha probado con
jugadores simulados, no con un grupo de personas. Está explicado en [docs/PUNTERIA.md](docs/PUNTERIA.md).

## Lo que conviene saber

- **El ratón no deja leer su configuración.** La app muestra la última que ha enviado ella.
- **El teclado informa de su luz**, así que también se ven los cambios hechos con Fn. Los colores por
  tecla y las teclas cambiadas no se pueden leer; la app guarda una copia.
- **Las macros y las multimedia del teclado necesitan MadHub abierto**, aunque sea en la bandeja. La app
  atiende la tecla en Windows y hace lo asignado en su lugar.
  - Valen para esa tecla en cualquier teclado conectado.
  - No actúan sobre programas abiertos como administrador.
  - Algunos juegos pueden no aceptarlas. Comprueba las normas del juego: su antitrampas podría
    considerarlas automatización.
- **Privacidad:** mientras haya macros o multimedia asignadas, la app ve las pulsaciones para reconocer
  esas teclas. No guarda lo que escribes y no se conecta a internet.
- Los datos están en `%APPDATA%\MadHub`: `config.json`, `keyboard.json`, `aim.json` y `madhub.log`.

## Código

Python y PySide6 (Qt). Para generar el `.exe` en Windows, con Python 3.10 o posterior, ejecuta
`compilar.bat`. Para ejecutarlo desde el código y pasar las pruebas:

```
pip install -r requirements.txt pytest
python main.py
python -m pytest
```

| Archivos | Qué hacen |
| --- | --- |
| `madhub/protocol.py` | Paquetes del ratón, sin abrir ningún dispositivo |
| `madhub/device.py`, `controller.py` | Comunicación con el ratón y estado |
| `madhub/kb_protocol.py`, `kb_layout.py` | Paquetes y teclas del teclado |
| `madhub/keyboard.py`, `kb_store.py` | Comunicación con el teclado y copia de lo que no se puede leer |
| `madhub/macro_player.py` | Macros y multimedia del teclado en Windows |
| `madhub/aim/` | Puntería: ejercicios, cálculo y lectura del ratón ([diseño](docs/PUNTERIA.md)) |
| `madhub/ui/` | Ventana y bandeja |
| `tests/` | Pruebas, con ratón y teclado simulados |
| `herramientas/` | Sondeo de solo lectura y pruebas paso a paso |

## Créditos y licencia

- El protocolo del teclado sale de [kbm-driver](https://github.com/notneonworksout-maker/kbm-driver)
  (MIT), hecho para el EvoFox Ronin. Sin ese trabajo no habría sido posible.
- El del ratón se entendió a partir de la web de configuración oficial.
- El cálculo de la sensibilidad está adaptado de [XR SensLab](https://github.com/Xyronb1/XR-SensLab)
  (Apache 2.0).
- El código y la documentación se han hecho con Claude, de Anthropic. Las pruebas con los dispositivos
  reales las ha hecho una persona.

Licencia [MIT](LICENSE). Las de los componentes incluidos están en
[AVISOS-DE-TERCEROS.md](AVISOS-DE-TERCEROS.md).
