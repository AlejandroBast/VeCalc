# VeCalc

VeCalc permite pasar el cursor por un dibujo y consultar la ecuación de cada contorno. La interfaz está en un único `index.html`. Python se encarga de leer la geometría y calcular las medidas. Todo se ejecuta en el equipo.

## Ejecutar en Windows

Necesitas Python 3.10 o posterior y un navegador moderno. La aplicación usa la biblioteca estándar de Python.

1. Abre PowerShell en la carpeta del proyecto que contiene `servidor.py`.
2. Ejecuta `py servidor.py`.
3. Abre [http://127.0.0.1:8765](http://127.0.0.1:8765). Verás el oso de ejemplo.

Para cerrar el servidor, pulsa **Ctrl+C** en PowerShell. Si el puerto está ocupado, puedes elegir otro con `py servidor.py --puerto 8766`.

## Probar los ejemplos

Pasa el cursor por el extremo derecho de la cabeza del oso. En el punto **(3, 3)**, el inspector muestra la circunferencia **x² + (y − 3)² = 9**, la tangente vertical **x = 3**, la longitud **6π ≈ 18,85 u** y el área **9π ≈ 28,27 u²**. La sonrisa es la parábola **y = 0,5x² + 1** para **−1 ≤ x ≤ 1**. En su punto más bajo la tangente es horizontal.

Haz clic para fijar un punto. **Esc** o **Soltar punto** reanuda el seguimiento. También puedes elegir un tramo con el selector del inspector. Arrastra para desplazar el plano y usa la rueda para acercarte al cursor. **Ajustar** recupera la vista inicial.

**Abrir imagen** admite SVG, PNG y JPG. **Exportar datos JSON** guarda las ecuaciones, dominios, modelos y medidas. **Guardar vista PNG** descarga la vista actual del plano con su selección.

Para probar el reconocimiento de píxeles, abre [figuras.png](ejemplos/figuras.png) desde **Abrir imagen**. A la izquierda hay una elipse inclinada 30° con semiejes de 36 y 14 píxeles. Su área teórica es 504π ≈ 1.583,36 u². A la derecha hay un rectángulo de 60 × 30 píxeles. Sus cuatro lados encierran 1.800 u².

## Cómo interpreta las imágenes

- **SVG.** Lee rectas, círculos, elipses, rectángulos, polígonos, polilíneas y trazados con comandos M, L, H, V, Q, T, C, S, A y Z. Respeta el `viewBox`, los grupos y las transformaciones geométricas. Dibuja los contornos con un estilo uniforme. Los textos, imágenes incrustadas, referencias `use` y estilos CSS externos quedan fuera del análisis. La interfaz indica los elementos omitidos.
- **PNG y JPG.** El análisis usa una copia en grises de hasta 400 píxeles en su lado mayor. El plano conserva la imagen original para verla al ampliar. Python detecta los bordes por contraste y ajusta circunferencias y elipses, incluidas las inclinadas. Si el borde se aleja demasiado del óvalo, lo aproxima con rectas. Las coordenadas y el error se expresan en píxeles originales. Funciona mejor con siluetas y trazos sobre un fondo uniforme. Un trazo grueso puede generar un borde interior y otro exterior.
- **Coordenadas.** El centro de la imagen es el origen y el eje Y crece hacia arriba. En SVG, una unidad corresponde a una unidad del `viewBox`. En una imagen rasterizada, corresponde a un píxel original. El zoom solo cambia la vista.
- **Medidas.** La longitud corresponde al tramo seleccionado. Las curvas usan integración de Simpson adaptativa. El inspector calcula el área de óvalos completos, rectángulos y polígonos simples de hasta 256 lados. En SVG también reconoce una vuelta completa formada por arcos de la misma elipse y el área entre un arco y su cuerda. Si un trazado contiene varios contornos cerrados compatibles, cada uno muestra su propia área. Para hallar el área neta de una figura con un agujero, se resta el área interior del agujero a la del contorno exterior.
- **Error de ajuste.** En imágenes rasterizadas se muestra la raíz de la media de las distancias al cuadrado entre las muestras del borde y el modelo. En las rectas se usa la proyección sobre el segmento. En los óvalos se compara cada muestra con el punto de la elipse sobre el mismo radio desde el centro.

## Estructura

| Archivo | Responsabilidad |
| --- | --- |
| `index.html` | Interfaz, archivos locales, plano y seguimiento del cursor. Contiene el HTML, CSS y JavaScript. |
| `servidor.py` | Sirve la página y recibe las solicitudes de análisis en el equipo local. |
| `vecalc/svg.py` | Lee elementos SVG y aplica sus transformaciones. |
| `vecalc/trazados.py` | Interpreta los comandos de los trazados SVG. |
| `vecalc/contornos.py` | Detecta y aproxima los bordes de imágenes rasterizadas. |
| `vecalc/geometria.py` | Representa curvas y calcula ecuaciones, dominios, derivadas, longitudes y áreas. |
| `ejemplos/oso.svg` | Dibujo que carga la aplicación al iniciar. |
| `ejemplos/figuras.png` | Elipse inclinada y rectángulo para comprobar el reconocimiento de píxeles. |

El icono original está en `assets/icon.svg`.

## Pruebas locales

Si tienes la carpeta local `pruebas/`, puedes comprobar el motor de cálculo y las rutas del servidor con este comando.

```powershell
py -m unittest discover -s pruebas -v
```
