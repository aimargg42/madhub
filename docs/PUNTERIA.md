# Sección «Puntería»: diseño

Ayuda a encontrar la sensibilidad con la que una persona apunta mejor, y a practicar.

- **Lo que se mide** es el recorrido del ratón por vuelta completa (cm/360), que reúne el DPI y la
  sensibilidad del juego. No existe un DPI «exacto»: se da un valor con su margen.
- **Prueba:** calentamiento y diez bloques de unos 50 s. Cinco sensibilidades (de 0,64 a 1,57 veces la
  actual), dos veces cada una y en orden aleatorio, sin decir cuál es cada una. Cada bloque tiene dianas
  sueltas y seguimiento. Entre bloques se puede descansar, y Esc la deja a medias para seguir después.
- **Cálculo:** cada ronda da un puntaje; un proceso gaussiano estima la curva puntaje/sensibilidad y su
  duda. Si la mejora esperada es menor del 1 % o su probabilidad menor del 80 %, el resultado es
  «quédate como estás». Las pruebas del mismo juego se suman (las seis últimas).
- **Aplicar:** el número para el juego, o el DPI del ratón (de 50 en 50).
- **Comprobar giro:** compara una vuelta real en el juego con la de la app y corrige la diferencia.
- **Fuera:** mira o zoom, mapas y armas.

## Formas consideradas

1. Propia, dentro de MadHub (elegida): un solo programa y puede cambiar el DPI.
2. Adaptar XR SensLab como programa aparte: más completa, pero otra tecnología y más tamaño.

El estimador y el reparto de sensibilidades están adaptados de
[XR SensLab](https://github.com/Xyronb1/XR-SensLab) (Apache 2.0). Lo que se ha probado y lo que no, en
[PRUEBAS.md](PRUEBAS.md).
