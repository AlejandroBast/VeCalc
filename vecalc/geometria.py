"""Modelos de curvas en coordenadas cartesianas."""

from dataclasses import dataclass
from functools import cached_property
from math import ceil, comb, cos, dist, hypot, isclose, pi, sin, sqrt, tau

Punto = tuple[float, float]
Matriz = tuple[float, float, float, float, float, float]
IDENTIDAD: Matriz = (1, 0, 0, 1, 0, 0)


def componer(m: Matriz, n: Matriz) -> Matriz:
    """Aplica primero n y después m, como en los grupos anidados de SVG."""
    a, b, c, d, e, f = m
    g, h, i, j, k, l = n
    return (a*g + c*h, b*g + d*h, a*i + c*j, b*i + d*j,
            a*k + c*l + e, b*k + d*l + f)


def transformar(m: Matriz, punto: Punto, *, vector=False) -> Punto:
    a, b, c, d, e, f = m
    x, y = punto
    if vector:
        return a*x + c*y, b*x + d*y
    return a*x + c*y + e, b*x + d*y + f


def numero(valor):
    if abs(valor) < 1e-12:
        return "0"
    return f"{valor:.7g}".replace("-", "−")


def expresion(terminos):
    partes = []
    for coeficiente, variable in terminos:
        if abs(coeficiente) < 1e-12:
            continue
        magnitud = abs(coeficiente)
        factor = "" if variable and isclose(magnitud, 1, rel_tol=1e-12) else numero(magnitud)
        signo = (" − " if coeficiente < 0 else " + ") if partes else ("−" if coeficiente < 0 else "")
        partes.append(signo + factor + variable)
    return "".join(partes) or "0"


def polinomio(coeficientes, variable):
    potencias = ("", variable, variable + "²", variable + "³")
    return expresion((coeficientes[i], potencias[i]) for i in reversed(range(len(coeficientes))))


def diferencia(variable, centro):
    if abs(centro) < 1e-12:
        return variable
    return f"({variable} {'−' if centro > 0 else '+'} {numero(abs(centro))})"


def coeficientes_bezier(valores):
    # Las diferencias sucesivas convierten los controles Bézier al polinomio en t.
    grado = len(valores) - 1
    resultado = []
    while valores:
        resultado.append(comb(grado, len(resultado)) * valores[0])
        valores = [b - a for a, b in zip(valores, valores[1:])]
    return resultado


def evaluar(coeficientes, t):
    valor = 0
    for coeficiente in reversed(coeficientes):
        valor = valor*t + coeficiente
    return valor


def derivar(coeficientes):
    return [i * coeficientes[i] for i in range(1, len(coeficientes))]


def integrar(funcion, tolerancia=1e-8):
    """Simpson adaptativo sobre el intervalo del modelo, de 0 a 1."""
    def refinar(a, b, fa, fm, fb, anterior, margen, profundidad):
        medio = (a+b)/2
        fi = funcion((a+medio)/2)
        fd = funcion((medio+b)/2)
        izquierda = (medio-a) * (fa+4*fi+fm)/6
        derecha = (b-medio) * (fm+4*fd+fb)/6
        cambio = izquierda + derecha - anterior
        if profundidad == 0 or abs(cambio) <= 15*margen:
            return izquierda + derecha + cambio/15
        return (refinar(a, medio, fa, fi, fm, izquierda, margen/2, profundidad-1)
                + refinar(medio, b, fm, fd, fb, derecha, margen/2, profundidad-1))

    # Los paneles iniciales evitan que una elipse periódica se muestree siempre en la misma fase.
    total = 0
    paneles = 8
    for i in range(paneles):
        a, b = i/paneles, (i+1)/paneles
        inicio, medio, fin = funcion(a), funcion((a+b)/2), funcion(b)
        estimacion = (b-a) * (inicio + 4*medio + fin)/6
        margen = tolerancia * max(1/paneles, abs(estimacion))
        total += refinar(a, b, inicio, medio, fin, estimacion, margen, 16)
    return total


@dataclass
class Curva:
    controles: tuple[Punto, ...] = ()
    centro: Punto | None = None
    eje_cos: Punto = (0, 0)
    eje_sen: Punto = (0, 0)
    inicio: float = 0
    barrido: float = tau
    error: float | None = None
    area_figura: float | None = None

    @cached_property
    def coeficientes(self):
        return tuple(coeficientes_bezier(list(eje)) for eje in zip(*self.controles))

    @cached_property
    def velocidades(self):
        return tuple(derivar(eje) for eje in self.coeficientes)

    def punto(self, t):
        if self.centro is None:
            return tuple(evaluar(eje, t) for eje in self.coeficientes)
        angulo = self.inicio + self.barrido*t
        return tuple(c + u*cos(angulo) + v*sin(angulo)
                     for c, u, v in zip(self.centro, self.eje_cos, self.eje_sen))

    def velocidad(self, t):
        if self.centro is None:
            return tuple(evaluar(eje, t) for eje in self.velocidades)
        angulo = self.inicio + self.barrido*t
        return tuple(self.barrido * (-u*sin(angulo) + v*cos(angulo))
                     for u, v in zip(self.eje_cos, self.eje_sen))

    @property
    def completa(self):
        return self.centro is not None and isclose(abs(self.barrido), tau)

    @property
    def determinante(self):
        u, v = self.eje_cos, self.eje_sen
        return u[0]*v[1] - u[1]*v[0]

    @property
    def forma_elipse(self):
        # Estos coeficientes describen el óvalo con independencia del ángulo inicial.
        ux, uy = self.eje_cos
        vx, vy = self.eje_sen
        return ux*ux + vx*vx, uy*uy + vy*vy, ux*uy + vx*vy

    def describir_bezier(self):
        cx, cy = self.coeficientes
        dx, dy = self.velocidades
        tipo = {2: "Recta", 3: "Bézier cuadrática", 4: "Bézier cúbica"}[len(self.controles)]
        if all(abs(valor) < 1e-12 for valor in dx):
            ys = [p[1] for p in self.controles]
            dominio = f"{numero(min(ys))} ≤ y ≤ {numero(max(ys))}" if len(ys) == 2 else "0 ≤ t ≤ 1"
            return tipo, f"x = {numero(cx[0])}", dominio, "Tangente vertical en los puntos regulares"
        if abs(cx[1]) > 1e-12 and all(abs(valor) < 1e-12 for valor in cx[2:]):
            # Con x lineal en t se puede mostrar directamente y como función de x.
            en_x = [sum(cy[i]*comb(i, k)*(-cx[0])**(i-k)/cx[1]**i for i in range(k, len(cy)))
                    for k in range(len(cy))]
            limites = sorted((self.controles[0][0], self.controles[-1][0]))
            dominio = f"{numero(limites[0])} ≤ x ≤ {numero(limites[1])}"
            if len(en_x) == 3 and abs(en_x[2]) > 1e-12:
                tipo = "Parábola"
            return tipo, "y = " + polinomio(en_x, "x"), dominio, "dy/dx = " + polinomio(derivar(en_x), "x")
        ecuacion = f"x(t) = {polinomio(cx, 't')}\ny(t) = {polinomio(cy, 't')}"
        derivada = f"dy/dx = ({polinomio(dy, 't')}) / ({polinomio(dx, 't')})"
        return tipo, ecuacion, "0 ≤ t ≤ 1", derivada

    def describir_elipse(self):
        h, k = self.centro
        ux, uy = self.eje_cos
        vx, vy = self.eje_sen
        a2, b2, cruce = self.forma_elipse
        a, b = sqrt(a2), sqrt(b2)
        alineada = abs(cruce) <= 1e-10*a*b
        circular = alineada and isclose(a, b, rel_tol=1e-10)
        tipo = "Circunferencia" if circular else "Elipse"
        if not self.completa:
            tipo = "Arco circular" if circular else "Arco elíptico"
        x, y = diferencia("x", h), diferencia("y", k)
        if alineada:
            if circular:
                ecuacion = f"{x}² + {y}² = {numero(a2)}"
                derivada = f"dy/dx = −{x} / {y}"
            else:
                ecuacion = f"{x}²/{numero(a2)} + {y}²/{numero(b2)} = 1"
                derivada = f"dy/dx = −{numero(b2/a2)}·{x} / {y}"
        else:
            ecuacion = (f"x = {expresion([(h, ''), (ux, 'cos(θ)'), (vx, 'sen(θ)')])}\n"
                        f"y = {expresion([(k, ''), (uy, 'cos(θ)'), (vy, 'sen(θ)')])}")
            derivada = (f"dy/dx = ({expresion([(-uy, 'sen(θ)'), (vy, 'cos(θ)')])})"
                        f" / ({expresion([(-ux, 'sen(θ)'), (vx, 'cos(θ)')])})")
        if self.completa:
            dominio = f"{numero(h-a)} ≤ x ≤ {numero(h+a)}"
            if not alineada:
                dominio = "0 ≤ θ ≤ 2π\n" + dominio
        else:
            # La rama de un arco queda identificada incluso después de una reflexión.
            if alineada:
                ecuacion += (f"\nx(θ) = {expresion([(h, ''), (ux, 'cos(θ)'), (vx, 'sen(θ)')])}"
                             f"\ny(θ) = {expresion([(k, ''), (uy, 'cos(θ)'), (vy, 'sen(θ)')])}")
            dominio = f"θ = {expresion([(self.inicio, ''), (self.barrido, 't')])}, 0 ≤ t ≤ 1"
        return tipo, ecuacion, dominio, derivada

    def datos(self):
        if self.centro is None:
            tipo, ecuacion, dominio, derivada = self.describir_bezier()
            modelo = {"controles": self.controles, "coeficientes": self.coeficientes}
            pasos = 1 if len(self.controles) == 2 else 72
        else:
            tipo, ecuacion, dominio, derivada = self.describir_elipse()
            modelo = {"centro": self.centro, "coseno": self.eje_cos, "seno": self.eje_sen,
                      "inicio": self.inicio, "barrido": self.barrido}
            pasos = max(10, ceil(128*abs(self.barrido)/tau))
        muestras = [self.punto(i/pasos) for i in range(pasos+1)]
        if len(self.controles) == 2:
            longitud = dist(*self.controles)
        else:
            longitud = integrar(lambda t: hypot(*self.velocidad(t)))
        area = pi*abs(self.determinante) if self.completa else self.area_figura
        return {"tipo": tipo, "ecuacion": ecuacion, "dominio": dominio, "derivada": derivada,
                "modelo": modelo, "muestras": muestras, "longitud": longitud,
                "area": area, "error": self.error}


def linea(inicio, fin):
    return Curva(controles=(inicio, fin))


def se_cruzan(a, b, c, d):
    def giro(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])

    for eje in (0, 1):
        if max(a[eje], b[eje]) < min(c[eje], d[eje]) or max(c[eje], d[eje]) < min(a[eje], b[eje]):
            return False
    return giro(a, b, c)*giro(a, b, d) <= 0 and giro(c, d, a)*giro(c, d, b) <= 0


def asignar_area_poligonal(tramos):
    if not 3 <= len(tramos) <= 256 or any(len(tramo.controles) != 2 for tramo in tramos):
        return
    lados = [tramo.controles for tramo in tramos]
    for i, (a, b) in enumerate(lados):
        for j in range(i+2, len(lados)):
            if i == 0 and j == len(lados)-1:
                continue
            if se_cruzan(a, b, *lados[j]):
                return
    ox, oy = lados[0][0]
    area = abs(sum((a[0]-ox)*(b[1]-oy) - (a[1]-oy)*(b[0]-ox) for a, b in lados))/2
    if area > 0:
        for tramo in tramos:
            tramo.area_figura = area


def asignar_area_contorno(tramos):
    """Asigna el área de un subtrazado cerrado cuando se reconoce su frontera."""
    arcos = [tramo for tramo in tramos if tramo.centro is not None]
    if not arcos:
        asignar_area_poligonal(tramos)
        return

    primero = arcos[0]
    if primero.determinante == 0:
        return
    if len(tramos) == 2 and len(arcos) == 1 and any(len(t.controles) == 2 for t in tramos):
        # Un arco y su cuerda encierran el sector menos el triángulo orientado.
        angulo = primero.barrido
        area = abs(primero.determinante * (angulo - sin(angulo)))/2
    elif len(arcos) == len(tramos) and isclose(sum(abs(a.barrido) for a in arcos), tau):
        xx, yy, xy = primero.forma_elipse
        tolerancia = 1e-9 * sqrt(min(xx, yy))
        sentido = primero.barrido * primero.determinante
        for arco in arcos[1:]:
            x2, y2, cruce = arco.forma_elipse
            if (sentido * arco.barrido * arco.determinante <= 0
                    or dist(arco.centro, primero.centro) > tolerancia
                    or not isclose(xx, x2) or not isclose(yy, y2)
                    or abs(xy-cruce) > 1e-9*sqrt(xx*yy)):
                return
        area = pi * abs(primero.determinante)
    else:
        return
    for tramo in tramos:
        tramo.area_figura = area
