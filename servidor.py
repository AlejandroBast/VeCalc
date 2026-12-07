"""Sirve la página y las dos operaciones de análisis en el equipo local."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from vecalc.contornos import LADO_MAXIMO, analizar_mapa
from vecalc.svg import analizar_svg

RAIZ = Path(__file__).resolve().parent
ARCHIVOS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/assets/icon.svg": ("assets/icon.svg", "image/svg+xml"),
    "/ejemplos/oso.svg": ("ejemplos/oso.svg", "image/svg+xml"),
    "/ejemplos/figuras.png": ("ejemplos/figuras.png", "image/png"),
}


class Solicitudes(BaseHTTPRequestHandler):
    def responder(self, contenido, tipo, codigo=200):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(contenido)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(contenido)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # El navegador puede cerrar una carga al abrir otro archivo.

    def json(self, datos, codigo=200):
        contenido = json.dumps(datos, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self.responder(contenido, "application/json; charset=utf-8", codigo)

    def do_GET(self):
        ruta = urlsplit(self.path).path
        if ruta == "/api/configuracion":
            self.json({"lado_maximo": LADO_MAXIMO})
            return
        if ruta not in ARCHIVOS:
            self.json({"error": "Ruta desconocida."}, 404)
            return
        nombre, tipo = ARCHIVOS[ruta]
        self.responder((RAIZ/nombre).read_bytes(), tipo)

    def do_POST(self):
        url = urlsplit(self.path)
        if url.path not in ("/api/svg", "/api/mapa"):
            self.json({"error": "Ruta desconocida."}, 404)
            return
        try:
            longitud = int(self.headers.get("Content-Length", "0"))
            limite = 4*1024*1024 if url.path == "/api/svg" else LADO_MAXIMO**2
            if not 0 < longitud <= limite:
                self.json({"error": "El archivo está vacío o supera el tamaño admitido."}, 413)
                return
            contenido = self.rfile.read(longitud)
            if len(contenido) != longitud:
                raise ValueError("La carga de la imagen quedó incompleta.")
            if url.path == "/api/svg":
                datos = analizar_svg(contenido)
            else:
                parametros = parse_qs(url.query)
                dimensiones = [int(parametros[nombre][0]) for nombre in ("ancho", "alto", "original_x", "original_y")]
                datos = analizar_mapa(contenido, *dimensiones)
            self.json(datos)
        except (KeyError, IndexError):
            self.json({"error": "Faltan las dimensiones de la imagen."}, 400)
        except (ArithmeticError, ValueError) as error:
            self.json({"error": str(error) or "Datos de imagen inválidos."}, 400)


def iniciar():
    argumentos = argparse.ArgumentParser(description="Inspector matemático de imágenes")
    argumentos.add_argument("--puerto", type=int, default=8765, help="Puerto local (predeterminado: 8765)")
    puerto = argumentos.parse_args().puerto
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Solicitudes)
    except OSError as error:
        raise SystemExit(f"No se pudo abrir el puerto {puerto}. Prueba con --puerto 8766.\n{error}") from error
    with servidor:
        print(f"VeCalc está en http://127.0.0.1:{servidor.server_port}  •  Ctrl+C para salir.", flush=True)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    iniciar()
