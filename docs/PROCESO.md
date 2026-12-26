# Cómo se hizo, y cómo repetirlo con otro teclado o ratón

Es el proceso que seguimos, con lo que salió mal. No garantiza que funcione con tu dispositivo: depende
de que acepte configuración por USB y de que puedas averiguar su formato.

## Antes de empezar: seguridad

- **No envíes órdenes al azar.** Entre ellas puede haber un borrado, un reinicio de fábrica o la entrada
  al modo de actualización de firmware.
- **No reutilices paquetes de otro dispositivo** sin un indicio de que usa el mismo protocolo. Nuestro
  primer sondeo del teclado enviaba un paquete del ratón a todas las interfaces; lo descartamos.
- **Empieza leyendo.** Después cambia algo visible y reversible, como una luz.
- **No toques el firmware.**
- Trabaja con tus propios dispositivos. Respeta las licencias del código que leas y da crédito.

## 1. Identificar el dispositivo

Un dispositivo USB tiene un fabricante (VID) y un producto (PID), y dentro varias interfaces HID. Una
escribe las teclas o mueve el cursor; la configuración suele ir por otra, propia del fabricante.

```
pip install hidapi
python herramientas/sondear_hid.py
python herramientas/sondear_hid.py 1A2C B820
```

Busca una interfaz con `usage_page` de `0xFF00` en adelante y con informes `output` o `feature`. No
siempre es así: el MadMouse usa la página `0x000A`.

| | MadMouse Neo | KatBoard Neo |
| --- | --- | --- |
| VID:PID | `04F3:026E` cable, `04F3:026F` 2,4 GHz | `1A2C:B820` |
| Canal de configuración | página `000A`, segunda colección | página `FF02`, uso `0002`, interfaz 0 |
| Se le escribe con | Feature Report 6, 32 bytes | Output Report sin ID, 64 bytes |

El nombre que ves en la caja no siempre es el que importa: el teclado se presenta como «Shinetek
Technology», y esa fue la pista clave.

## 2. Averiguar el protocolo

Por orden de facilidad:

### a) Hay una web de configuración (así se hizo el ratón)

Si funciona en Chrome o Edge con WebHID, el protocolo está en su JavaScript.

1. Abre las herramientas de desarrollo y busca en el código `sendFeatureReport` y `sendReport`.
2. Sigue hacia atrás quién monta los bytes: función, campos y suma de comprobación.
3. Captura lo que envía de verdad. En la consola, **antes** de cambiar nada en la web:

```js
for (const name of ["sendFeatureReport", "sendReport"]) {
  const original = HIDDevice.prototype[name];
  HIDDevice.prototype[name] = function (id, data) {
    const view = ArrayBuffer.isView(data)
      ? new Uint8Array(data.buffer, data.byteOffset, data.byteLength) : new Uint8Array(data);
    console.log(name, id, [...view].map(x => x.toString(16).padStart(2, "0")).join(""));
    return original.call(this, id, data);
  };
}
```

4. Cambia **un solo ajuste cada vez** y mira qué bytes varían.

Guarda esos paquetes: son la mejor prueba posible para tu programa.

### b) Hay un programa oficial

Captura el tráfico USB con Wireshark y USBPcap mientras cambias un ajuste cada vez. En el ratón también
hicimos capturas, pero el protocolo completo salió del código de la web.

**No publiques las capturas**: pueden contener lo que has tecleado y datos de otros dispositivos.

### c) No hay nada oficial (así se hizo el teclado)

Muchas marcas venden productos con la electrónica de otro fabricante. Busca en GitHub y en la web:

- el VID, solo y con el PID;
- el nombre del fabricante que devuelve el sondeo;
- la página y el uso del canal de configuración.

Con «Shinetek», `1A2C` y `FF02` apareció
[kbm-driver](https://github.com/notneonworksout-maker/kbm-driver), para el EvoFox Ronin: otro teclado,
con el mismo VID y el mismo canal. Era una hipótesis, y había que comprobarla. Mira también si
[OpenRGB](https://openrgb.org/) o [QMK/VIA](https://www.caniusevia.com/) admiten tu modelo.

Si no aparece nada, puede que no se pueda. Probar a ciegas no compensa el riesgo.

## 3. Comprobar la hipótesis paso a paso

Los guiones reales están en [`herramientas/katboard`](../herramientas/katboard). Son **solo para el
KatBoard Neo**: adáptalos, no los ejecutes con otro dispositivo.

1. **Preguntar el estado.** Es una consulta. Si la respuesta no tiene la cabecera esperada o no contiene
   el VID y PID del propio teclado, el guion se para.
2. **Pedir permiso** y cambiar la luz: rojo, azul, brillo mínimo, un efecto.
3. **Preguntar a la persona qué ve** y guardarlo junto a los bytes. Que el dispositivo acepte un paquete
   no demuestra que haga lo que crees.
4. **Un cambio de tecla**, uno solo, que se deshace al final aunque algo falle.

Lo que aprendimos:

- El brillo 0 no era «mínimo», era apagado. Solo se supo preguntando.
- El teclado contesta con el estado **anterior** a la orden. Hay que volver a consultar.
- El DPI del ratón va por ejes. Con un solo paquete solo cambiaba uno, y sin una pausa entre los dos se
  perdía el segundo.
- El canal que da la telemetría del ratón y el que acepta órdenes son distintos: enviar al primero
  devuelve «Función incorrecta».

## 4. Escribir el programa

1. **Separa los paquetes del dispositivo.** `protocol.py` y `kb_protocol.py` solo convierten valores en
   bytes. Así se prueban sin nada conectado.
2. **Compara con paquetes reales, byte a byte**, no con lo que tú crees que deberían ser.
3. **Haz un dispositivo simulado** que imite también lo raro: el de `tests/fake_keyboard.py` contesta con
   el estado atrasado, como el real.
4. **Habla con el dispositivo en un hilo aparte**, para que la ventana no se bloquee, y junta los cambios
   rápidos: al mover un deslizador solo interesa el último valor.
5. **Decide qué hacer con lo que no se puede leer.** Aquí se guarda una copia y se dice en la interfaz.
6. **Confirma después de enviar** y, si no se puede, no digas que ha funcionado.

## 5. Adaptarlo a tu distribución de teclas

Las posiciones de luz del EvoFox Ronin servían para casi todo, pero tres teclas del KatBoard no
coincidían. Hay 108 posiciones y 69 teclas.

- **Primer intento:** encender una posición y pedir que pulses esa tecla. Muchas posiciones no tienen
  tecla, así que el teclado se quedaba a oscuras y parecía un fallo.
- **Solución:** encenderlo todo con 4 colores y preguntar «¿de qué color ves Esc?». Cada color es una
  cifra en base 4 de la posición; con 4 respuestas se distinguen 256.

![Ajustar teclas](capturas/ajustar-teclas.png)

El código está en `madhub/ui/fit.py`. Funciona con cualquier teclado que tenga color por tecla.

## 6. Cuando el dispositivo no sabe hacer algo

El KatBoard acepta que una flecha pase a ser «Silenciar», pero después esa tecla no envía nada.

1. **Descartar el cambio de teclas:** asignar la letra A a la misma flecha. Escribía la «a», luego el
   cambio funcionaba y el problema era ese código.
2. **Intento fallido:** asignar F13 a F24 y que la app reaccionara a ellas. En el registro se vio que
   tampoco llegaban a Windows.
3. **Solución:** dejar la tecla normal y atenderla en Windows (`WH_KEYBOARD_LL`). La app la descarta y
   hace lo asignado (`madhub/macro_player.py`).

La lección es que el simulador daba por bueno el segundo intento. **Solo el dispositivo real confirma.**
Un registro que diga qué se envió y qué llegó ahorra versiones a ciegas.

## 7. Compilar y probar

Se empaqueta con PyInstaller en un solo `.exe`. Orden de las pruebas:

1. pruebas automáticas con dispositivos simulados;
2. el `.exe` en Wine: arranque, bandeja, macros;
3. el dispositivo real, con una lista corta de qué probar.

En [PRUEBAS.md](PRUEBAS.md) está qué se confirmó en cada nivel.

## Lista para tu dispositivo

- [ ] VID, PID, fabricante e interfaces
- [ ] Canal de configuración y tamaño de los informes
- [ ] Protocolo encontrado, con su fuente y licencia
- [ ] Una consulta que no cambia nada, con respuesta coherente
- [ ] Un cambio visible y reversible, confirmado a ojo
- [ ] Paquetes reales guardados como pruebas
- [ ] Órdenes peligrosas anotadas para no enviarlas
- [ ] Dispositivo simulado
- [ ] Lista de lo probado en real y de lo que no

## Cómo se trabajó con Claude

La persona tenía los dispositivos y decidía; Claude investigaba, programaba y pasaba las pruebas. El
ciclo era corto: un guion o una versión, una prueba concreta en el equipo, y el resultado de vuelta.
Lo que mejor funcionó fue devolver **el registro completo** y describir lo que se veía, en vez de
«no va».
