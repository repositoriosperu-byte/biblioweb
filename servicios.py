import os
from datetime import date
from typing import Any, Dict, List
import streamlit as st
from supabase import Client, create_client
from modelos import Libro, Prestamo, Usuario


def obtener_cliente_supabase() -> Client:
    """Obtiene la conexión a Supabase desde st.secrets o variables de entorno."""
    url = None
    key = None

    try:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
    except Exception:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_KEY")

    if not url or not key:
        raise RuntimeError(
            "Faltan SUPABASE_URL y SUPABASE_KEY. Configúralos en .streamlit/secrets.toml o variables de entorno."
        )

    return create_client(url, key)


class BibliotecaServicio:
    def __init__(self, db: Client):
        self.db = db

    # --- LIBROS ---
    def listar_libros(self) -> List[Dict[str, Any]]:
        resp = self.db.table("libros").select("*").order("id", desc=False).execute()
        return resp.data or []

    def registrar_libro(self, libro: Libro) -> Dict[str, Any]:
        payload = {
            "titulo": libro.titulo,
            "autor": libro.autor,
            "isbn": libro.isbn or None,
            "categoria": libro.categoria,
            "stock_total": libro.stock_total,
            "stock_disponible": libro.stock_disponible,
        }
        resp = self.db.table("libros").insert(payload).execute()
        if not resp.data:
            raise RuntimeError("No se pudo registrar el libro.")
        return resp.data[0]

    def ajustar_stock_libro(self, libro_id: int, nuevo_total: int) -> None:
        if nuevo_total < 0:
            raise ValueError("El stock total no puede ser negativo.")

        actual = self.db.table("libros").select("stock_total, stock_disponible").eq("id", libro_id).single().execute()
        data = actual.data
        diferencia = nuevo_total - data["stock_total"]
        nuevo_disponible = data["stock_disponible"] + diferencia

        if nuevo_disponible < 0:
            raise ValueError("No puedes reducir el stock por debajo de los libros actualmente prestados.")

        self.db.table("libros").update({
            "stock_total": nuevo_total,
            "stock_disponible": nuevo_disponible,
        }).eq("id", libro_id).execute()

    # --- USUARIOS ---
    def listar_usuarios(self) -> List[Dict[str, Any]]:
        resp = self.db.table("usuarios").select("*").order("id", desc=False).execute()
        return resp.data or []

    def registrar_usuario(self, usuario: Usuario) -> Dict[str, Any]:
        payload = {
            "codigo_o_dni": usuario.codigo_o_dni,
            "nombre_completo": usuario.nombre_completo,
            "correo": usuario.correo or None,
            "tipo_usuario": usuario.tipo_usuario,
            "activo": usuario.activo,
        }
        resp = self.db.table("usuarios").insert(payload).execute()
        if not resp.data:
            raise RuntimeError("No se pudo registrar el usuario.")
        return resp.data[0]

    # --- PRÉSTAMOS Y DEVOLUCIONES ---
    def listar_prestamos(self) -> List[Dict[str, Any]]:
        resp = (
            self.db.table("prestamos")
            .select("*, libros(titulo, autor), usuarios(nombre_completo, codigo_o_dni)")
            .order("id", desc=True)
            .execute()
        )
        return resp.data or []

    def registrar_prestamo(self, prestamo: Prestamo) -> Dict[str, Any]:
        if prestamo.fecha_devolucion_prevista < prestamo.fecha_prestamo:
            raise ValueError("La fecha de devolución prevista no puede ser anterior a la fecha de préstamo.")

        # Verificar disponibilidad del libro
        libro_resp = self.db.table("libros").select("stock_disponible, titulo").eq("id", prestamo.libro_id).single().execute()
        libro_data = libro_resp.data
        if not libro_data or libro_data["stock_disponible"] <= 0:
            raise ValueError("No hay ejemplares disponibles para este libro.")

        # Insertar préstamo
        payload = {
            "libro_id": prestamo.libro_id,
            "usuario_id": prestamo.usuario_id,
            "fecha_prestamo": prestamo.fecha_prestamo.isoformat(),
            "fecha_devolucion_prevista": prestamo.fecha_devolucion_prevista.isoformat(),
            "estado": "ACTIVO",
        }
        insert_resp = self.db.table("prestamos").insert(payload).execute()
        if not insert_resp.data:
            raise RuntimeError("No se pudo registrar el préstamo.")

        # Descontar stock disponible
        nuevo_disp = libro_data["stock_disponible"] - 1
        self.db.table("libros").update({"stock_disponible": nuevo_disp}).eq("id", prestamo.libro_id).execute()

        return insert_resp.data[0]

    def registrar_devolucion(self, prestamo_id: int, libro_id: int) -> None:
        hoy = date.today().isoformat()
        self.db.table("prestamos").update({
            "estado": "DEVUELTO",
            "fecha_devolucion_real": hoy,
        }).eq("id", prestamo_id).eq("estado", "ACTIVO").execute()

        libro_resp = self.db.table("libros").select("stock_total, stock_disponible").eq("id", libro_id).single().execute()
        data = libro_resp.data
        nuevo_disp = min(data["stock_total"], data["stock_disponible"] + 1)
        self.db.table("libros").update({"stock_disponible": nuevo_disp}).eq("id", libro_id).execute()