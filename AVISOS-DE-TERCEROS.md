# Avisos de terceros

MadHub no está hecho, avalado ni respaldado por MadKat, Shinetek, Elan ni Amkette (EvoFox). Los
nombres de marcas y productos son de sus dueños y aquí solo sirven para decir con qué es compatible.

## Protocolo del ratón

Se entendió leyendo el JavaScript de la web de configuración oficial, `hid-driver.top`. Este
repositorio no incluye el código de esa web, solo una implementación propia en Python. Los paquetes
que usan las pruebas como referencia los generó la web con un ratón simulado.

## Protocolo del teclado: kbm-driver

El formato de los paquetes, los nombres de los efectos y la mayoría de las posiciones de luz proceden
de [kbm-driver](https://github.com/notneonworksout-maker/kbm-driver), hecho para el EvoFox Ronin:

```
MIT License

Copyright (c) 2026 KBM Driver Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Cálculo de la sensibilidad: XR SensLab

`madhub/aim/estimate.py` es una adaptación a Python de `src/js/estimator.js` de
[XR SensLab](https://github.com/Xyronb1/XR-SensLab), y las sensibilidades de la prueba salen de su
`src/js/protocol.js`. Copyright 2026 Xyron, con licencia Apache 2.0:
[licencias/Apache-2.0.txt](licencias/Apache-2.0.txt). Los cambios se explican al principio del archivo.
Su aviso (NOTICE) dice:

```
XR SensLab
Copyright 2026 Xyron
```

## Bibliotecas incluidas en MadHub.exe

| Componente | Licencia |
| --- | --- |
| [Qt 6 y PySide6 6.8.3](https://doc.qt.io/qtforpython-6/) | LGPL v3 (también GPL y comercial) |
| [cython-hidapi 0.16.0](https://github.com/trezor/cython-hidapi) e [HIDAPI](https://github.com/libusb/hidapi) | A elegir: GPL v3, BSD o la original de HIDAPI |
| [Python 3](https://docs.python.org/3/license.html) | PSF License |
| [PyInstaller](https://pyinstaller.org/en/stable/license.html) (arranque del .exe) | GPL v2 con excepción para los programas que genera |

Qt y PySide6 se usan sin modificar. Para usar otra versión de ellos, cambia `requirements.txt` y
vuelve a generar el programa con `compilar.bat`.
