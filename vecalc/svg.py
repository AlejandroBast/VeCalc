"""Importa geometría SVG sin insertar el documento original en la página."""

import re
import xml.etree.ElementTree as XML
from math import cos, isfinite, pi, radians, sin, tan

from .geometria import Curva, IDENTIDAD, asignar_area_contorno, asignar_area_poligonal, componer, linea, transformar
from .trazados import MAXIMO_TRAMOS, NUMERO, leer_trazado, lista_numeros, numero_finito

NS_SVG = "http://www.w3.org/2000/svg"
GEOMETRIAS = {"line", "polyline", "polygon", "rect", "circle", "ellipse", "path"}
ORDEN = re.compile(r"\s*([a-zA-Z]+)\s*\(([^()]*)\)[\s,]*")


def medida(elemento, nombre, defecto=0):
    texto = elemento.get(nombre)
    if texto is None:
        return defecto
    texto = texto.strip().removesuffix("px")
    if not NUMERO.fullmatch(texto):
        raise ValueError(f"La medida {nombre} requiere unidades SVG o px.")
    return numero_finito(texto)


def transformaciones(texto):
    matriz = IDENTIDAD
    posicion = 0
    texto = texto.strip()
    while posicion < len(texto):
        orden = ORDEN.match(texto, posicion)
        if orden is None:
            raise ValueError("Transformación SVG inválida.")
        nombre, argumentos = orden.groups()
        v = lista_numeros(argumentos)
        if nombre == "matrix" and len(v) == 6:
            paso = tuple(v)
        elif nombre == "translate" and len(v) in (1, 2):
            paso = (1, 0, 0, 1, v[0], v[1] if len(v) == 2 else 0)
        elif nombre == "scale" and len(v) in (1, 2):
            paso = (v[0], 0, 0, v[-1], 0, 0)
        elif nombre == "rotate" and len(v) in (1, 3):
            c, s = cos(radians(v[0])), sin(radians(v[0]))
            x, y = v[1:] if len(v) == 3 else (0, 0)
            paso = (c, s, -s, c, x-c*x+s*y, y-s*x-c*y)
        elif nombre in ("skewX", "skewY") and len(v) == 1:
            inclinacion = tan(radians(v[0]))
            paso = (1, 0, inclinacion, 1, 0, 0) if nombre == "skewX" else (1, inclinacion, 0, 1, 0, 0)
        else:
            raise ValueError(f"Transformación no compatible ({nombre}).")
        matriz = componer(matriz, paso)
        posicion = orden.end()
    return matriz


def poligonal(puntos, cerrada):
    if len(puntos) < 2:
        return []
    pares = zip(puntos, puntos[1:] + ([puntos[0]] if cerrada else []))
    return [linea(a, b) for a, b in pares if a != b]


def rectangulo(elemento, matriz):
    x, y = medida(elemento, "x"), medida(elemento, "y")
    w, h = medida(elemento, "width"), medida(elemento, "height")
    if min(w, h) <= 0:
        return []
    rx = medida(elemento, "rx", None)
    ry = medida(elemento, "ry", rx)
    rx = min(w/2, max(0, (ry if rx is None else rx) or 0))
    ry = min(h/2, max(0, ry or 0))
    if rx == 0 or ry == 0:
        puntos = [(x, y), (x+w, y), (x+w, y+h), (x, y+h)]
        tramos = poligonal([transformar(matriz, p) for p in puntos], True)
    else:
        arco = f"A {rx} {ry} 0 0 1"
        texto = (f"M {x+rx} {y} H {x+w-rx} {arco} {x+w} {y+ry} "
                 f"V {y+h-ry} {arco} {x+w-rx} {y+h} H {x+rx} {arco} {x} {y+h-ry} "
                 f"V {y+ry} {arco} {x+rx} {y} Z")
        tramos = leer_trazado(texto, matriz)[0][0]
    area = abs(matriz[0]*matriz[3]-matriz[1]*matriz[2]) * (w*h - (4-pi)*rx*ry)
    for tramo in tramos:
        tramo.area_figura = area
    return tramos


def curvas_elemento(tipo, elemento, matriz):
    if tipo == "line":
        inicio = transformar(matriz, (medida(elemento, "x1"), medida(elemento, "y1")))
        fin = transformar(matriz, (medida(elemento, "x2"), medida(elemento, "y2")))
        return poligonal([inicio, fin], False)
    if tipo in ("polygon", "polyline"):
        valores = lista_numeros(elemento.get("points", ""))
        if len(valores) % 2:
            raise ValueError("Hay una coordenada sin pareja.")
        puntos = [transformar(matriz, punto) for punto in zip(valores[::2], valores[1::2])]
        tramos = poligonal(puntos, tipo == "polygon")
        if tipo == "polygon" or (puntos and puntos[0] == puntos[-1]):
            asignar_area_poligonal(tramos)
        return tramos
    if tipo == "rect":
        return rectangulo(elemento, matriz)
    if tipo in ("circle", "ellipse"):
        rx = medida(elemento, "r" if tipo == "circle" else "rx")
        ry = rx if tipo == "circle" else medida(elemento, "ry")
        if min(rx, ry) <= 0:
            return []
        centro = transformar(matriz, (medida(elemento, "cx"), medida(elemento, "cy")))
        return [Curva(centro=centro, eje_cos=transformar(matriz, (rx, 0), vector=True),
                      eje_sen=transformar(matriz, (0, ry), vector=True))]
    caminos = leer_trazado(elemento.get("d", ""), matriz)
    for tramos, cerrado in caminos:
        if cerrado:
            asignar_area_contorno(tramos)
    return [curva for tramos, _ in caminos for curva in tramos]


def analizar_svg(contenido):
    texto_seguro = contenido.replace(b"\x00", b"").lower()
    if b"<!doctype" in texto_seguro or b"<!entity" in texto_seguro:
        raise ValueError("El SVG contiene una declaración de tipo o entidad no admitida.")
    try:
        raiz = XML.fromstring(contenido)
    except (XML.ParseError, LookupError) as error:
        raise ValueError("El archivo SVG no contiene XML válido.") from error
    if raiz.tag not in ("svg", f"{{{NS_SVG}}}svg"):
        raise ValueError("El documento debe tener una raíz svg.")
    if "viewBox" in raiz.attrib:
        caja = lista_numeros(raiz.get("viewBox"))
        if len(caja) != 4:
            raise ValueError("El viewBox necesita cuatro números.")
        x, y, ancho, alto = caja
    else:
        x, y = 0, 0
        ancho, alto = medida(raiz, "width", 300), medida(raiz, "height", 150)
    if min(ancho, alto) <= 0:
        raise ValueError("El SVG necesita un ancho y un alto positivos.")
    mundo = (1, 0, 0, -1, -x-ancho/2, y+alto/2)
    pendientes = [(raiz, mundo)]
    curvas, avisos = [], set()
    while pendientes:
        elemento, padre = pendientes.pop()
        tipo = elemento.tag.removeprefix(f"{{{NS_SVG}}}")
        if tipo in {"defs", "title", "desc", "metadata", "symbol"}:
            continue
        estilo = dict(parte.split(":", 1) for parte in elemento.get("style", "").replace(" ", "").split(";") if ":" in parte)
        if estilo.get("display", elemento.get("display")) == "none" or estilo.get("visibility", elemento.get("visibility")) == "hidden":
            continue
        try:
            matriz = componer(padre, transformaciones(elemento.get("transform", "")))
            if not all(isfinite(n) and abs(n) <= 1e12 for n in matriz):
                raise ValueError("Transformación fuera de rango.")
            if any(clave in estilo or clave in elemento.attrib for clave in ("clip-path", "mask", "filter")):
                avisos.add("Los recortes, máscaras y filtros se muestran según su geometría base.")
            if "transform" in estilo:
                avisos.add("Se omitió una transformación definida mediante CSS.")
                continue
            if elemento is raiz or tipo == "g":
                pendientes.extend((hijo, matriz) for hijo in reversed(list(elemento)))
            elif tipo in GEOMETRIAS:
                nuevos = curvas_elemento(tipo, elemento, matriz)
                for curva in nuevos:
                    if curva.centro is not None and abs(curva.determinante) == 0:
                        continue
                    if curva.controles and all(p == curva.controles[0] for p in curva.controles):
                        continue
                    curvas.append(curva)
            else:
                avisos.add(f"Elemento omitido: {tipo.split('}')[-1]}.")
        except (ValueError, ArithmeticError) as error:
            avisos.add(f"{tipo}: {error}")
        if len(curvas) > MAXIMO_TRAMOS:
            raise ValueError(f"El SVG supera los {MAXIMO_TRAMOS} tramos. Usa un dibujo más sencillo.")
    if not curvas:
        detalle = " ".join(sorted(avisos)[:3])
        raise ValueError(("No se encontraron contornos compatibles. " + detalle).strip())
    return {"ancho": ancho, "alto": alto, "unidad": "1 u = 1 unidad SVG",
            "avisos": sorted(avisos), "curvas": [curva.datos() for curva in curvas]}
