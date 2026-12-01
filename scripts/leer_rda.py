"""Lector mínimo de ficheros .rda (formato XDR de R, versiones 2 y 3).

Solo interpreta datos: no ejecuta nada. Rechaza funciones, entornos y cualquier otro tipo
que no haga falta. Devuelve las columnas simples de la primera tabla del fichero.
"""

import bz2
import gzip
import lzma
import struct
from pathlib import Path

import numpy as np

NA_INT = -(2**31)


def descomprimir(ruta):
    b = Path(ruta).read_bytes()
    for magia, f in ((b"BZh", bz2.decompress), (b"\x1f\x8b", gzip.decompress), (b"\xfd7zXZ", lzma.decompress)):
        if b.startswith(magia):
            return f(b)
    return b


class Lector:
    def __init__(self, b):
        self.b, self.i, self.refs = b, 0, []

    def tomar(self, n):
        if n < 0 or self.i + n > len(self.b):
            raise ValueError("Fichero .rda incompleto o no válido")
        self.i += n
        return self.b[self.i - n:self.i]

    def entero(self):
        return struct.unpack(">i", self.tomar(4))[0]

    def largo(self):
        n = self.entero()
        return (self.entero() << 32) + (self.entero() & 0xFFFFFFFF) if n == -1 else n

    def atributos(self, hay):
        return dict(self.pares(self.item())) if hay else {}

    @staticmethod
    def pares(x):
        return x if isinstance(x, list) else []

    def item(self):
        """Devuelve el valor. Los vectores son (valores, atributos); las listas de pares, [(nombre, valor)]."""
        f = self.entero()
        tipo, hay_attr, hay_tag = f & 0xFF, bool(f & 0x200), bool(f & 0x400)
        if tipo == 2:  # lista de pares: en bucle, para no agotar la recursión
            salida = []
            while tipo == 2:
                if hay_attr:
                    self.item()
                nombre = self.item() if hay_tag else None
                salida.append((nombre, self.item()))
                f = self.entero()
                tipo, hay_attr, hay_tag = f & 0xFF, bool(f & 0x200), bool(f & 0x400)
            if tipo != 254:
                raise ValueError("Lista de pares no admitida")
            return salida
        if tipo in (254, 242, 253, 251, 252):  # NULL, entornos vacío/global, etc.: sin contenido
            return None
        if tipo == 255:
            n = f >> 8
            return self.refs[(n or self.entero()) - 1]
        if tipo == 1:
            nombre = self.item()
            self.refs.append(nombre)
            return nombre
        if tipo == 9:
            n = self.entero()
            return None if n == -1 else self.tomar(n).decode("latin-1" if f >> 12 & 4 else "utf-8", "replace")
        if tipo == 238:  # ALTREP: vectores compactos de R 3.5+
            return self.altrep()
        if tipo in (10, 13):
            v = np.frombuffer(self.tomar(4 * self.largo()), ">i4").astype(float)
            v[v == NA_INT] = np.nan
        elif tipo == 14:
            v = np.frombuffer(self.tomar(8 * self.largo()), ">f8").astype(float)
        elif tipo in (16, 19):
            v = [self.item() for _ in range(self.largo())]
        else:
            raise ValueError(f"Tipo de R no admitido: {tipo} (byte {self.i})")
        return v, self.atributos(hay_attr)

    def altrep(self):
        info, estado, attr = self.item(), self.item(), self.item()
        clase = info[0][1]
        attrs = dict(self.pares(attr))
        if clase in ("compact_intseq", "compact_realseq"):
            n, ini, paso = estado[0]
            return ini + paso * np.arange(int(n)), attrs
        if str(clase).startswith("wrap_"):
            return (estado[0][0] if isinstance(estado, tuple) else estado[0][1])[0], attrs
        raise ValueError(f"ALTREP no admitido: {clase}")


def leer_tabla(ruta):
    """(nombre, {columna: vector}) de la primera tabla. Omite las columnas que no son simples."""
    b = descomprimir(ruta)
    if b[:5] not in (b"RDX2\n", b"RDX3\n"):
        raise ValueError("No es un .rda en formato XDR")
    x = Lector(b)
    x.tomar(5)
    if x.tomar(2) != b"X\n":
        raise ValueError("Formato no admitido")
    version = x.entero()
    x.tomar(8)
    if version == 3:
        x.tomar(x.entero())
    nombre, (columnas, attrs) = x.item()[0]
    tabla = {}
    for col, valor in zip(attrs["names"][0], columnas):
        if not isinstance(valor, tuple):
            continue
        v, a = valor
        if isinstance(v, np.ndarray):
            if "levels" in a:  # factor → texto
                niveles = a["levels"][0]
                v = [None if np.isnan(k) else niveles[int(k) - 1] for k in v]
            tabla[col] = v
        elif v and all(s is None or isinstance(s, str) for s in v):
            tabla[col] = v
    return nombre, tabla
