from datetime import date, timedelta
import pandas as pd
import streamlit as st
from modelos import Libro, Prestamo, Usuario
from servicios import BibliotecaServicio, obtener_cliente_supabase

st.set_page_config(page_title="Sistema de Biblioteca (3 Capas)", page_icon="📚", layout="wide")
st.title("📚 Sistema de Gestión de Biblioteca")
st.caption("Arquitectura en 3 Capas: `modelos.py` · `servicios.py` · `app.py` con Supabase")

try:
    cliente = obtener_cliente_supabase()
    servicio = BibliotecaServicio(cliente)
except Exception as e:
    st.error(f"Error de conexión a Supabase: {e}")
    st.stop()

tab_resumen, tab_libros, tab_usuarios, tab_prestamos = st.tabs([
    "📊 Resumen",
    "📖 Libros",
    "👤 Usuarios",
    "🔄 Préstamos y Devoluciones",
])

# --- TAB 1: RESUMEN ---
with tab_resumen:
    libros = servicio.listar_libros()
    usuarios = servicio.listar_usuarios()
    prestamos = servicio.listar_prestamos()

    total_ejemplares = sum(x.get("stock_total", 0) for x in libros)
    disponibles = sum(x.get("stock_disponible", 0) for x in libros)
    prestamos_activos = sum(1 for p in prestamos if p.get("estado") == "ACTIVO")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Títulos registrados", len(libros))
    c2.metric("Ejemplares disponibles", f"{disponibles} / {total_ejemplares}")
    c3.metric("Usuarios", len(usuarios))
    c4.metric("Préstamos activos", prestamos_activos)

    if prestamos:
        st.subheader("Últimos movimientos de préstamos")
        filas = [
            {
                "ID": p["id"],
                "Libro": (p.get("libros") or {}).get("titulo", "—"),
                "Usuario": (p.get("usuarios") or {}).get("nombre_completo", "—"),
                "Préstamo": p["fecha_prestamo"],
                "Vence": p["fecha_devolucion_prevista"],
                "Devuelto": p.get("fecha_devolucion_real") or "—",
                "Estado": p["estado"],
            }
            for p in prestamos
        ]
        st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)

# --- TAB 2: LIBROS ---
with tab_libros:
    col_form, col_tabla = st.columns([1, 2])

    with col_form:
        st.subheader("Registrar nuevo libro")
        with st.form("form_libro", clear_on_submit=True):
            titulo = st.text_input("Título *")
            autor = st.text_input("Autor *")
            isbn = st.text_input("ISBN")
            categoria = st.text_input("Categoría", value="General")
            stock_total = st.number_input("Cantidad de ejemplares", min_value=1, value=1, step=1)
            enviar_libro = st.form_submit_button("Guardar libro")

        if enviar_libro:
            try:
                nuevo_libro = Libro(
                    titulo=titulo,
                    autor=autor,
                    isbn=isbn,
                    categoria=categoria,
                    stock_total=int(stock_total),
                )
                servicio.registrar_libro(nuevo_libro)
                st.success("Libro registrado correctamente.")
                st.rerun()
            except Exception as e:
                st.error(f"No se pudo guardar: {e}")

    with col_tabla:
        st.subheader("Catálogo de libros")
        libros = servicio.listar_libros()
        if libros:
            st.dataframe(pd.DataFrame(libros), use_container_width=True, hide_index=True)

            st.markdown("**Actualizar stock total de un libro**")
            opciones_libros = {f"{l['id']} - {l['titulo']} (Disp: {l['stock_disponible']}/{l['stock_total']})": l for l in libros}
            seleccion = st.selectbox("Selecciona un libro", list(opciones_libros.keys()))
            libro_sel = opciones_libros[seleccion]
            nuevo_stock = st.number_input(
                "Nuevo stock total",
                min_value=0,
                value=int(libro_sel["stock_total"]),
                step=1,
                key="nuevo_stock_input",
            )
            if st.button("Actualizar stock"):
                try:
                    servicio.ajustar_stock_libro(libro_sel["id"], int(nuevo_stock))
                    st.success("Stock actualizado.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al actualizar stock: {e}")
        else:
            st.info("Aún no hay libros registrados.")

# --- TAB 3: USUARIOS ---
with tab_usuarios:
    col_u_form, col_u_tabla = st.columns([1, 2])

    with col_u_form:
        st.subheader("Registrar usuario")
        with st.form("form_usuario", clear_on_submit=True):
            codigo_o_dni = st.text_input("DNI o Código *")
            nombre_completo = st.text_input("Nombre completo *")
            correo = st.text_input("Correo electrónico")
            tipo_usuario = st.selectbox("Tipo de usuario", ["Estudiante", "Docente", "Externo"])
            enviar_usuario = st.form_submit_button("Guardar usuario")

        if enviar_usuario:
            try:
                nuevo_usuario = Usuario(
                    codigo_o_dni=codigo_o_dni,
                    nombre_completo=nombre_completo,
                    correo=correo,
                    tipo_usuario=tipo_usuario,
                )
                servicio.registrar_usuario(nuevo_usuario)
                st.success("Usuario registrado correctamente.")
                st.rerun()
            except Exception as e:
                st.error(f"No se pudo guardar: {e}")

    with col_u_tabla:
        st.subheader("Usuarios registrados")
        usuarios = servicio.listar_usuarios()
        if usuarios:
            st.dataframe(pd.DataFrame(usuarios), use_container_width=True, hide_index=True)
        else:
            st.info("No hay usuarios registrados.")

# --- TAB 4: PRÉSTAMOS Y DEVOLUCIONES ---
with tab_prestamos:
    libros_disp = [l for l in servicio.listar_libros() if l.get("stock_disponible", 0) > 0]
    usuarios_act = [u for u in servicio.listar_usuarios() if u.get("activo", True)]

    st.subheader("Registrar nuevo préstamo")
    if libros_disp and usuarios_act:
        with st.form("form_prestamo", clear_on_submit=True):
            mapa_libros = {f"{l['titulo']} — {l['autor']} ({l['stock_disponible']} disp.)": l["id"] for l in libros_disp}
            mapa_usuarios = {f"{u['nombre_completo']} ({u['codigo_o_dni']})": u["id"] for u in usuarios_act}

            libro_label = st.selectbox("Libro disponible", list(mapa_libros.keys()))
            usuario_label = st.selectbox("Usuario", list(mapa_usuarios.keys()))
            fecha_prevista = st.date_input(
                "Fecha de devolución prevista",
                value=date.today() + timedelta(days=7),
                min_value=date.today(),
            )
            btn_prestar = st.form_submit_button("Registrar préstamo")

        if btn_prestar:
            try:
                prestamo = Prestamo(
                    libro_id=mapa_libros[libro_label],
                    usuario_id=mapa_usuarios[usuario_label],
                    fecha_devolucion_prevista=fecha_prevista,
                )
                servicio.registrar_prestamo(prestamo)
                st.success("Préstamo registrado y stock actualizado.")
                st.rerun()
            except Exception as e:
                st.error(f"Error al registrar préstamo: {e}")
    else:
        st.warning("Necesitas al menos un libro con stock disponible y un usuario activo para registrar préstamos.")

    st.divider()
    st.subheader("Préstamos activos (devolución)")
    prestamos_activos_lista = [p for p in servicio.listar_prestamos() if p.get("estado") == "ACTIVO"]

    if prestamos_activos_lista:
        for p in prestamos_activos_lista:
            titulo_lib = (p.get("libros") or {}).get("titulo", f"Libro #{p['libro_id']}")
            nombre_usr = (p.get("usuarios") or {}).get("nombre_completo", f"Usuario #{p['usuario_id']}")
            vencido = p["fecha_devolucion_prevista"] < date.today().isoformat()
            badge = "⚠️ VENCIDO" if vencido else "🟢 En plazo"

            c_info, c_btn = st.columns([4, 1])
            c_info.write(
                f"**Préstamo #{p['id']}** | **{titulo_lib}** → *{nombre_usr}* "
                f"| Vence: `{p['fecha_devolucion_prevista']}` | {badge}"
            )
            if c_btn.button("Marcar devuelto", key=f"dev_{p['id']}"):
                try:
                    servicio.registrar_devolucion(p["id"], p["libro_id"])
                    st.success(f"Devolución registrada para Préstamo #{p['id']}.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al devolver: {e}")
    else:
        st.info("No hay préstamos activos pendientes de devolución.")