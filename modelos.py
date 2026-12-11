from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Libro:
    titulo: str
    autor: str
    categoria: str = "General"
    isbn: Optional[str] = None
    stock_total: int = 1
    stock_disponible: Optional[int] = None
    id: Optional[int] = None

    def __post_init__(self):
        self.titulo = self.titulo.strip()
        self.autor = self.autor.strip()
        self.categoria = self.categoria.strip() or "General"
        if not self.titulo:
            raise ValueError("El título del libro es obligatorio.")
        if not self.autor:
            raise ValueError("El autor del libro es obligatorio.")
        if self.stock_total < 0:
            raise ValueError("El stock total no puede ser negativo.")
        if self.stock_disponible is None:
            self.stock_disponible = self.stock_total
        if self.stock_disponible < 0 or self.stock_disponible > self.stock_total:
            raise ValueError("El stock disponible debe estar entre 0 y el stock total.")


@dataclass
class Usuario:
    codigo_o_dni: str
    nombre_completo: str
    tipo_usuario: str = "Estudiante"
    correo: Optional[str] = None
    activo: bool = True
    id: Optional[int] = None

    def __post_init__(self):
        self.codigo_o_dni = self.codigo_o_dni.strip()
        self.nombre_completo = self.nombre_completo.strip()
        if not self.codigo_o_dni:
            raise ValueError("El código o DNI es obligatorio.")
        if not self.nombre_completo:
            raise ValueError("El nombre completo es obligatorio.")


@dataclass
class Prestamo:
    libro_id: int
    usuario_id: int
    fecha_devolucion_prevista: date
    fecha_prestamo: date = date.today()
    fecha_devolucion_real: Optional[date] = None
    estado: str = "ACTIVO"
    id: Optional[int] = None