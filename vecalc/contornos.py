"""Detecta bordes de dibujos de alto contraste y ajusta modelos en píxeles originales."""

from math import atan2, cos, dist, hypot, sin, sqrt

from .geometria import Curva, asignar_area_poligonal, linea

LADO_MAXIMO = 400


def umbral_otsu(pixeles):
    histograma = [0]*256
    for valor in pixeles:
        histograma[valor] += 1
    total = len(pixeles)
    suma = sum(valor*cantidad for valor, cantidad in enumerate(histograma))
    peso, parcial = 0, 0
    mejor, umbral = -1, 0
    for valor, cantidad in enumerate(histograma):
        peso += cantidad
        parcial += valor*cantidad
        if 0 < peso < total:
            diferencia = parcial/peso - (suma-parcial)/(total-peso)
            puntaje = peso*(total-peso)*diferencia**2
            if puntaje > mejor:
                mejor, umbral = puntaje, valor
    return umbral


# Cada celda conecta lados (arriba, derecha, abajo, izquierda) según sus cuatro esquinas.
CONEXIONES = ((), ((3, 0),), ((0, 1),), ((3, 1),),
              ((1, 2),), ((3, 0), (1, 2)), ((0, 2),), ((3, 2),),
              ((2, 3),), ((2, 0),), ((0, 1), (2, 3)), ((1, 2),),
              ((3, 1),), ((0, 1),), ((3, 0),), ())


def recorrer_bordes(mascara, ancho, alto):
    fila_vacia = bytes(ancho+2)
    filas = [fila_vacia]
    for y in range(alto):
        filas.append(b"\x00" + mascara[y*ancho:(y+1)*ancho] + b"\x00")
    filas.append(fila_vacia)
    enlaces = {}
    for y in range(alto+1):
        arriba, abajo = filas[y:y+2]
        for x in range(ancho+1):
            caso = arriba[x] + 2*arriba[x+1] + 4*abajo[x+1] + 8*abajo[x]
            if caso in (0, 15):
                continue
            lados = ((x, y-0.5), (x+0.5, y), (x, y+0.5), (x-0.5, y))
            for primero, segundo in CONEXIONES[caso]:
                a, b = lados[primero], lados[segundo]
                enlaces.setdefault(a, []).append(b)
                enlaces.setdefault(b, []).append(a)
        if len(enlaces) > 120_000:
            raise ValueError("La imagen tiene demasiados bordes. Prueba con un dibujo más sencillo.")

    for inicio in list(enlaces):
        if inicio not in enlaces:
            continue
        puntos = []
        anterior, actual = None, inicio
        while actual in enlaces:
            puntos.append(actual)
            primero, segundo = enlaces.pop(actual)
            siguiente = segundo if primero == anterior else primero
            anterior, actual = actual, siguiente
        if len(puntos) >= 8:
            yield puntos


def distancia_segmento(punto, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    norma = dx*dx + dy*dy
    if norma == 0:
        return dist(punto, a)
    t = ((punto[0]-a[0])*dx + (punto[1]-a[1])*dy)/norma
    t = min(1, max(0, t))
    return dist(punto, (a[0]+t*dx, a[1]+t*dy))


def probar_elipse(puntos, centro, a, b, angulo, paso):
    if min(a, b) < 3.5*paso or max(a, b) > 5*min(a, b):
        return None
    if abs(a-b) <= 0.65*paso:
        a = b = (a+b)/2
        angulo = 0
    c, s = cos(angulo), sin(angulo)
    h, k = centro
    tolerancia = min(1.5*paso, 0.45*paso + 0.015*min(a, b))
    suma = 0
    for x, y in puntos:
        u, v = (x-h)*c + (y-k)*s, -(x-h)*s + (y-k)*c
        radio = hypot(u/a, v/b)
        if radio == 0:
            return None
        error = hypot(u, v) * abs(1 - 1/radio)
        if error > 2.5*tolerancia:
            return None
        suma += error**2
    rms = sqrt(suma/len(puntos))
    if rms > tolerancia:
        return None
    return Curva(centro=centro, eje_cos=(a*c, a*s), eje_sen=(-b*s, b*c), error=rms)


def ajustar_elipse(puntos, paso):
    xs, ys = zip(*puntos)
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    h, k = (xmin+xmax)/2, (ymin+ymax)/2
    a, b = (xmax-xmin)/2, (ymax-ymin)/2
    if min(a, b) < 3.5*paso:
        return None
    alineada = probar_elipse(puntos, (h, k), a, b, 0, paso)
    if alineada:
        return alineada

    # Integramos los momentos del interior: la densidad de muestras varía según la inclinación.
    area_doble = suma_x = suma_y = suma_xx = suma_yy = suma_xy = 0
    x0, y0 = puntos[-1][0]-h, puntos[-1][1]-k
    for px, py in puntos:
        x, y = px-h, py-k
        peso = x0*y - x*y0
        area_doble += peso
        suma_x += peso*(x0+x)
        suma_y += peso*(y0+y)
        suma_xx += peso*(x0*x0 + x0*x + x*x)
        suma_yy += peso*(y0*y0 + y0*y + y*y)
        suma_xy += peso*(2*x0*y0 + x0*y + x*y0 + 2*x*y)
        x0, y0 = x, y
    if area_doble == 0:
        return None
    cx, cy = suma_x/(3*area_doble), suma_y/(3*area_doble)
    xx = suma_xx/(6*area_doble) - cx*cx
    yy = suma_yy/(6*area_doble) - cy*cy
    xy = suma_xy/(12*area_doble) - cx*cy
    diferencia = hypot(xx-yy, 2*xy)
    if xx+yy <= diferencia:
        return None
    # En una elipse, la varianza sobre cada eje principal es el semieje al cuadrado dividido por cuatro.
    a, b = sqrt(2*(xx+yy+diferencia)), sqrt(2*(xx+yy-diferencia))
    angulo = atan2(2*xy, xx-yy)/2
    return probar_elipse(puntos, (h+cx, k+cy), a, b, angulo, paso)


def alinear_lados(puntos, indices, tolerancia):
    vertices = [list(puntos[i]) for i in indices[:-1]]
    for lado, (inicio, fin) in enumerate(zip(indices, indices[1:])):
        interior = puntos[inicio+1:fin]
        if len(interior) < 3:
            continue
        # El borde de píxeles bisela medio píxel en la esquina de un lado recto.
        for eje in (0, 1):
            nivel = interior[0][eje]
            if (all(p[eje] == nivel for p in interior)
                    and abs(puntos[inicio][eje]-nivel) <= tolerancia
                    and abs(puntos[fin][eje]-nivel) <= tolerancia):
                vertices[lado][eje] = vertices[(lado+1) % len(vertices)][eje] = nivel
    return [tuple(p) for p in vertices]


def ajustar_rectas(puntos, tolerancia):
    # Dividir un anillo en dos antes de simplificar evita una primera recta de longitud cero.
    opuesto = max(range(len(puntos)), key=lambda i: dist(puntos[0], puntos[i]))
    puntos = [*puntos, puntos[0]]
    pendientes = [(0, opuesto), (opuesto, len(puntos)-1)]
    extremos = {0, opuesto, len(puntos)-1}
    while pendientes:
        inicio, fin = pendientes.pop()
        if fin-inicio < 2:
            continue
        distancias = [(distancia_segmento(puntos[i], puntos[inicio], puntos[fin]), i)
                      for i in range(inicio+1, fin)]
        distancia, indice = max(distancias)
        if distancia > tolerancia:
            extremos.add(indice)
            pendientes.extend(((inicio, indice), (indice, fin)))
    tramos = []
    indices = sorted(extremos)
    vertices = alinear_lados(puntos, indices, tolerancia)
    for lado, (inicio, fin) in enumerate(zip(indices, indices[1:])):
        a, b = vertices[lado], vertices[(lado+1) % len(vertices)]
        if a == b:
            continue
        errores = [distancia_segmento(p, a, b) for p in puntos[inicio:fin+1]]
        tramo = linea(a, b)
        tramo.error = sqrt(sum(error**2 for error in errores)/len(errores))
        tramos.append(tramo)
    asignar_area_poligonal(tramos)
    return tramos


def analizar_mapa(pixeles, ancho, alto, original_x, original_y):
    if not (0 < ancho <= LADO_MAXIMO and 0 < alto <= LADO_MAXIMO and len(pixeles) == ancho*alto):
        raise ValueError("Las dimensiones y la cantidad de píxeles no coinciden.")
    if not (ancho <= original_x <= 100_000 and alto <= original_y <= 100_000):
        raise ValueError("Dimensiones originales inválidas.")
    curvas, avisos = [], []
    if max(pixeles) != min(pixeles):
        umbral = umbral_otsu(pixeles)
        borde = pixeles[:ancho] + pixeles[-ancho:] + pixeles[::ancho] + pixeles[ancho-1::ancho]
        fondo_claro = sum(valor > umbral for valor in borde) >= len(borde)/2
        mascara = bytes((valor <= umbral) == fondo_claro for valor in pixeles)
        sx, sy = original_x/ancho, original_y/alto
        paso = max(sx, sy)
        for borde in recorrer_bordes(mascara, ancho, alto):
            puntos = [(x*sx-original_x/2, original_y/2-y*sy) for x, y in borde]
            elipse = ajustar_elipse(puntos, paso)
            curvas.extend([elipse] if elipse else ajustar_rectas(puntos, 1.15*paso))
            if len(curvas) > 1800:
                raise ValueError("La imagen produce demasiados tramos. Recorta el dibujo o aumenta el contraste.")
    if not curvas:
        avisos.append("Sin contornos detectables. Prueba con un dibujo de mayor contraste.")
    return {"ancho": original_x, "alto": original_y, "unidad": "1 u = 1 píxel original",
            "avisos": avisos, "curvas": [curva.datos() for curva in curvas]}
