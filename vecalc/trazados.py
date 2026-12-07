"""Lectura de los comandos del atributo d de un trazado SVG."""

import re
from math import atan2, cos, isfinite, radians, sin, sqrt, tau

from .geometria import Curva, linea, transformar

NUMERO = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
SEPARADORES = re.compile(r"[\s,]*")
MAXIMO_TRAMOS = 3000


def numero_finito(texto):
    valor = float(texto)
    if not isfinite(valor) or abs(valor) > 1e12:
        raise ValueError("Coordenada fuera del rango admitido.")
    return valor


class Lector:
    def __init__(self, texto):
        self.texto = texto
        self.posicion = 0

    def siguiente(self):
        self.posicion = SEPARADORES.match(self.texto, self.posicion).end()
        return self.texto[self.posicion:self.posicion + 1]

    def numero(self):
        self.siguiente()
        lectura = NUMERO.match(self.texto, self.posicion)
        if lectura is None:
            raise ValueError("Falta un número en el trazado.")
        self.posicion = lectura.end()
        return numero_finito(lectura[0])

    def bandera(self):
        valor = self.siguiente()
        if valor not in ("0", "1"):
            raise ValueError("La bandera de un arco debe ser 0 o 1.")
        self.posicion += 1
        return valor == "1"

    def punto(self, origen):
        return self.numero() + origen[0], self.numero() + origen[1]


def lista_numeros(texto):
    lector = Lector(texto)
    valores = []
    while lector.siguiente():
        valores.append(lector.numero())
    return valores


def crear_arco(inicio, fin, rx, ry, giro, grande, positivo, matriz):
    """Convierte los extremos del arco SVG en centro, ejes y ángulo recorrido."""
    if inicio == fin:
        return None
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0:
        return linea(transformar(matriz, inicio), transformar(matriz, fin))
    c, s = cos(radians(giro)), sin(radians(giro))
    dx, dy = (inicio[0]-fin[0])/2, (inicio[1]-fin[1])/2
    x, y = (c*dx+s*dy)/rx, (-s*dx+c*dy)/ry
    distancia = x*x + y*y
    if distancia > 1:
        factor = sqrt(distancia)
        rx, ry = rx*factor, ry*factor
        x, y = x/factor, y/factor
        distancia = 1
    lado = -1 if grande == positivo else 1
    altura = lado * sqrt(max(0, (1-distancia)/distancia))
    cx, cy = altura*y, -altura*x
    centro = ((inicio[0]+fin[0])/2 + c*rx*cx - s*ry*cy,
              (inicio[1]+fin[1])/2 + s*rx*cx + c*ry*cy)
    inicial = atan2(y-cy, x-cx)
    final = atan2(-y-cy, -x-cx)
    barrido = (final - inicial) % tau
    if not positivo:
        barrido -= tau
    return Curva(centro=transformar(matriz, centro),
                 eje_cos=transformar(matriz, (rx*c, rx*s), vector=True),
                 eje_sen=transformar(matriz, (-ry*s, ry*c), vector=True),
                 inicio=inicial, barrido=barrido)


def leer_trazado(texto, matriz):
    lector = Lector(texto)
    salida, tramos = [], []
    actual = inicial = (0, 0)
    comando = anterior = ""
    control_previo = (0, 0)
    cantidad = 0

    while caracter := lector.siguiente():
        if caracter.isalpha():
            comando = caracter
            lector.posicion += 1
        if not comando or (not anterior and comando.upper() != "M"):
            raise ValueError("El trazado debe comenzar con M.")
        tipo = comando.upper()
        origen = actual if comando.islower() else (0, 0)
        if tipo == "M":
            if tramos:
                salida.append((tramos, actual == inicial))
            tramos = []
            actual = inicial = lector.punto(origen)
            comando = "l" if comando.islower() else "L"
            anterior = tipo
            continue

        controles = [actual]
        if tipo == "Z":
            fin = inicial
            comando = ""
        elif tipo == "H":
            fin = (lector.numero() + origen[0], actual[1])
        elif tipo == "V":
            fin = (actual[0], lector.numero() + origen[1])
        elif tipo == "L":
            fin = lector.punto(origen)
        elif tipo in ("Q", "T", "C", "S"):
            if tipo in ("Q", "C"):
                controles.append(lector.punto(origen))
            else:
                compatibles = ("Q", "T") if tipo == "T" else ("C", "S")
                reflejado = (2*actual[0]-control_previo[0], 2*actual[1]-control_previo[1])
                controles.append(reflejado if anterior in compatibles else actual)
            if tipo in ("C", "S"):
                controles.append(lector.punto(origen))
            control_previo = controles[-1]
            fin = lector.punto(origen)
        elif tipo == "A":
            rx, ry, giro = lector.numero(), lector.numero(), lector.numero()
            grande, positivo = lector.bandera(), lector.bandera()
            fin = lector.punto(origen)
            arco = crear_arco(actual, fin, rx, ry, giro, grande, positivo, matriz)
            if arco is not None:
                tramos.append(arco)
        else:
            raise ValueError(f"Comando de trazado desconocido ({tipo}).")

        if tipo != "A" and (len(controles) > 1 or fin != actual):
            tramos.append(Curva(controles=tuple(transformar(matriz, p) for p in [*controles, fin])))
        if tipo == "Z":
            if tramos:
                salida.append((tramos, True))
            tramos = []
        actual, anterior = fin, tipo
        cantidad += 1
        if cantidad > MAXIMO_TRAMOS:
            raise ValueError("El trazado supera el límite de tramos.")
    if tramos:
        salida.append((tramos, actual == inicial))
    return salida
