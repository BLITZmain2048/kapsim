"""Rasteriza los SVG propios y escribe iconos ICO con imágenes PNG internas."""
import argparse
import os
from pathlib import Path
import struct

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


RAIZ = Path(__file__).resolve().parents[1]
MARCA = RAIZ / "python/kapsim/gui/recursos/marca"
NIVELES_ICO = (16, 24, 32, 48, 64, 128, 256)
NIVELES_PNG = (*NIVELES_ICO, 512, 1024)


def renderizar(svg, ancho, alto):
    renderer = QSvgRenderer(str(svg))
    if not renderer.isValid():
        raise ValueError(f"SVG inválido: {svg}")
    imagen = QImage(ancho, alto, QImage.Format.Format_ARGB32)
    imagen.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(pintor, QRectF(0, 0, ancho, alto))
    pintor.end()
    return imagen


def como_png(imagen):
    datos = QByteArray()
    salida = QBuffer(datos)
    salida.open(QIODevice.OpenModeFlag.WriteOnly)
    if not imagen.save(salida, "PNG"):
        raise OSError("Qt no pudo codificar la imagen PNG")
    return bytes(datos)


def guardar_ico(ruta, imagenes):
    cabecera = struct.pack("<HHH", 0, 1, len(imagenes))
    entradas, contenido = [], []
    posicion = 6 + 16 * len(imagenes)
    for tamano, png in imagenes.items():
        campo_tamano = tamano % 256
        entradas.append(struct.pack("<BBBBHHII", campo_tamano, campo_tamano,
                                    0, 0, 1, 32, len(png), posicion))
        contenido.append(png)
        posicion += len(png)
    ruta.write_bytes(cabecera + b"".join(entradas + contenido))


def hoja_comparativa(ruta):
    filas = (
        ("A   Conmutación", MARCA / "kapsim.svg"),
        ("B   Pulso PWM", RAIZ / "herramientas/marca_archivo/pwm.svg"),
        ("C   Senoide", RAIZ / "herramientas/marca_archivo/seno.svg"),
    )
    anchos = (16, 32, 64, 256)
    columnas = (56, 122, 204, 378)
    imagen = QImage(1120, 1040, QImage.Format.Format_RGB32)
    imagen.fill(QColor("#ffffff"))
    pintor = QPainter(imagen)
    pintor.setRenderHints(QPainter.RenderHint.Antialiasing |
                         QPainter.RenderHint.TextAntialiasing)
    pintor.setPen(QColor("#111827"))
    pintor.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    pintor.drawText(32, 46, "KAPSIM · conceptos de marca")
    for indice, (nombre, svg) in enumerate(filas):
        superior = 76 + indice * 316
        for lado, (fondo, texto, etiqueta) in enumerate((
            ("#f1f5f9", "#111827", "Fondo claro"),
            ("#111827", "#f1f5f9", "Fondo oscuro"),
        )):
            x = 32 + lado * 536
            pintor.fillRect(x, superior, 520, 296, QColor(fondo))
            pintor.setPen(QColor(texto))
            pintor.setFont(QFont("Segoe UI", 12, QFont.Weight.DemiBold))
            pintor.drawText(x + 14, superior + 24, nombre)
            pintor.setFont(QFont("Segoe UI", 9))
            pintor.drawText(x + 14, superior + 45, etiqueta)
            for centro, tamano in zip(columnas, anchos):
                # Centra cada tamaño en su propia columna sin remuestrearlo.
                pintor.drawImage(x + centro - tamano // 2,
                                 superior + 143 - tamano // 2,
                                 renderizar(svg, tamano, tamano))
                pintor.drawText(QRectF(x + centro - 38, superior + 274, 76, 20),
                                Qt.AlignmentFlag.AlignCenter, f"{tamano} px")
    pintor.end()
    ruta.write_bytes(como_png(imagen))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparativa", type=Path, help="Destino de la hoja de conceptos")
    args = parser.parse_args()
    app = QGuiApplication(["generar-marca"])
    if os.name == "nt" and not QFontDatabase.families():
        fuentes = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for nombre in ("segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(fuentes / nombre))
    png = {}
    for tamano in NIVELES_PNG:
        png[tamano] = como_png(renderizar(MARCA / "kapsim.svg", tamano, tamano))
        (MARCA / f"kapsim_{tamano}.png").write_bytes(png[tamano])
    monocromo = (MARCA / "kapsim_monocromo.svg").read_text("utf-8")
    (MARCA / "kapsim_monocromo_invertido.svg").write_text(
        monocromo.replace('fill="#111827"', 'fill="#f1f5f9"'), encoding="utf-8",
    )
    guardar_ico(MARCA / "kapsim.ico", {tamano: png[tamano] for tamano in NIVELES_ICO})
    guardar_ico(MARCA / "documento.ico", {
        tamano: como_png(renderizar(MARCA / "documento.svg", tamano, tamano))
        for tamano in NIVELES_ICO
    })
    if args.comparativa:
        hoja_comparativa(args.comparativa)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
