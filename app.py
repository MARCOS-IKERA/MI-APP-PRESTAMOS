import streamlit as st
import pandas as pd
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
from supabase import create_client, Client
import streamlit.components.v1 as components
import base64

# --- CONFIGURACIÓN INICIAL ---
st.set_page_config(page_title="EuricBank", page_icon="yvaNr.jpg", layout="wide")
st.markdown(
    """
    <style>
    #MainMenu {visibility: hidden;}
    header {visibility: hidden;}
    [data-testid="stStatusWidget"] {visibility: hidden;}
    .stAppDeployButton {display:none;}
    </style>
    """,
    unsafe_allow_html=True
)
# --- OCULTAR EL BOTÓN DE STREAMLIT Y BARRA SUPERIOR ---
hide_streamlit_style = """
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
[data-testid="stStatusWidget"] {visibility: hidden;}
.stAppDeployButton {display:none;}
</style>
"""
st.markdown(hide_streamlit_style, unsafe_allow_html=True)
# --- TRUCO PWA: INSTALAR COMO APP ---
manifest_json = """
{
  "name": "EuricBank",
  "short_name": "EuricBank",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#006241",
   "icons": [
    {
      "src": "/yvaNr.jpg",
      "sizes": "512x512",
      "type": "image/jpeg",
      "purpose": "any maskable"
    }
  ]
}
"""
b64_manifest = base64.b64encode(manifest_json.encode()).decode()
components.html(
    f"""
    <link rel="manifest" href="data:application/manifest+json;base64,{b64_manifest}">
    <script>
      if ('serviceWorker' in navigator) {{
        navigator.serviceWorker.register('/sw.js');
      }}
    </script>
    """,
    height=0,
)

# --- CONEXIÓN A SUPABASE ---
url = st.secrets["SUPABASE_URL"]
key = st.secrets["SUPABASE_KEY"]
supabase: Client = create_client(url, key)

# --- TRUCO DE DISEÑO: EMPUJAR EL LOGO AL FONDO DE LA BARRA LATERAL ---
st.sidebar.markdown(
    """
    <style>
    [data-testid="stSidebarUserContent"] {
        display: flex;
        flex-direction: column;
        min-height: 85vh; 
    }
    .logo-bottom {
        margin-top: auto; 
        padding-bottom: 20px;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# Menú de navegación (se queda arriba)
tipo_usuario = st.sidebar.radio("Ingresar como:", ["Cliente", "Administrador", "Simulador"])

# Logo en el fondo con tamaño normal y nítido
st.sidebar.markdown('<div class="logo-bottom">', unsafe_allow_html=True)
st.sidebar.image("yvaNr.jpg", width=220)
st.sidebar.markdown('</div>', unsafe_allow_html=True)

# --- FUNCIONES DE CÁLCULO ---
def calcular_deuda_diaria(monto_inicial, interes_diario_soles, fecha_inicio):
    hoy = date.today()
    fecha_ini = datetime.strptime(str(fecha_inicio), '%Y-%m-%d').date()
    dias_transcurridos = (hoy - fecha_ini).days
    if dias_transcurridos < 0: return monto_inicial, 0, 0.0
    interes_generado = (monto_inicial / 100) * interes_diario_soles * dias_transcurridos
    monto_actual = monto_inicial + interes_generado
    return round(monto_actual, 2), dias_transcurridos, round(interes_generado, 2)

def calcular_cuota(monto, tasa_interes, num_cuotas):
    if tasa_interes == 0:
        return monto / num_cuotas
    return monto * (tasa_interes * (1 + tasa_interes)**num_cuotas) / ((1 + tasa_interes)**num_cuotas - 1)

# ==========================================
# 1. PORTAL DEL CLIENTE (BÚSQUEDA ESTRICTA)
# ==========================================
if tipo_usuario == "Cliente":
    st.header("🔍 Consulta tu Deuda")
    st.write("Ingresa tu DNI o tu Nombre Completo (Nombre y 2 Apellidos).")
    
    busqueda = st.text_input("DNI o Nombre y Apellidos:")
    
    if st.button("Consultar"):
        if busqueda:
            texto = busqueda.strip().upper()
            palabras = texto.split()
            
            # Validación estricta
            es_dni = texto.isdigit() and len(texto) >= 6
            es_nombre_valido = len(palabras) >= 3
            
            if not es_dni and not es_nombre_valido:
                st.warning("⚠️ Por favor, ingresa tu DNI completo o tu Nombre y tus 2 Apellidos (ej. JUAN PEREZ GOMEZ). Para tu seguridad, no se permiten búsquedas con menos datos.")
            else:
                if es_dni:
                    # Búsqueda exacta por DNI
                    res_cli = supabase.table("clientes").select("*").eq("dni", texto).execute()
                else:
                    # Búsqueda exacta de la frase completa de nombres y apellidos
                    res_cli = supabase.table("clientes").select("*").ilike("nombres", f"%{texto}%").execute()
                
                if len(res_cli.data) == 0:
                    st.error("❌ No se encontró ningún cliente con esos datos exactos. Verifica que hayas escrito tu nombre y apellidos completos.")
                else:
                    if len(res_cli.data) > 1:
                        nombres_encontrados = [f"{c['nombres']} (DNI: {c['dni']})" for c in res_cli.data]
                        seleccion = st.selectbox("Se encontraron varios clientes. Selecciona el tuyo:", nombres_encontrados)
                        index = nombres_encontrados.index(seleccion)
                        cliente = res_cli.data[index]
                    else:
                        cliente = res_cli.data[0]
                    
                    st.success(f"Bienvenido(a), {cliente['nombres']}")
                    
                    res_p = supabase.table("prestamos").select("*").eq("cliente_id", cliente['id']).eq("estado", "activo").execute()
                    
                    if len(res_p.data) == 0:
                        st.info("🎉 ¡Felicidades! No tienes deudas pendientes en este momento.")
                    else:
                        for p in res_p.data:
                            st.write("---")
                            if p['frecuencia'] == "Diario Fijo":
                                deuda, dias, _ = calcular_deuda_diaria(p['monto'], p['interes'], p['fecha_inicio'])
                                st.write(f"**Préstamo Diario** (Iniciado: {p['fecha_inicio']})")
                                st.write(f"Capital inicial: S/ {p['monto']:,.2f}")
                                st.write(f"Días transcurridos: {dias}")
                                st.metric("TOTAL A PAGAR HOY", f"S/ {deuda:,.2f}")
                            else:
                                st.write(f"**Préstamo {p['frecuencia']}** (Iniciado: {p['fecha_inicio']})")
                                st.write(f"Monto: S/ {p['monto']:,.2f} | Cuotas: {p['num_cuotas']}")
                                
                                res_c = supabase.table("cuotas").select("*").eq("prestamo_id", p['id']).order("numero").execute()
                                if len(res_c.data) > 0:
                                    df_c = pd.DataFrame(res_c.data)
                                    st.write("Cronograma de pagos:")
                                    st.table(df_c[['numero', 'monto', 'fecha_vence', 'estado']])
                                    total_pagar = df_c['monto'].sum()
                                    st.metric("TOTAL DEL PRÉSTAMO", f"S/ {total_pagar:,.2f}")
                                else:
                                    st.success("Este préstamo no tiene cuotas registradas.")
        else:
            st.warning("Por favor, ingresa tu DNI o Nombre Completo.")

# ==========================================
# 2. SIMULADOR DE PRÉSTAMOS
# ==========================================
elif tipo_usuario == "Simulador":
    st.header("🧮 Simulador de Préstamos")
    st.write("Calcula tu cuota estimada.")
    
    if "sim_key" not in st.session_state:
        st.session_state.sim_key = 0

    tipo = st.selectbox("Modalidad de Pago", ["Mensual", "Semanal", "Diario Fijo"], key=f"tipo_sim_{st.session_state.sim_key}")
    
    TASA_FIJA_MENSUAL = 10.0  
    TASA_DIARIA_POR_CIEN = 0.50 

    if tipo == "Diario Fijo":
        monto = st.number_input("Monto a Prestar (S/)", min_value=0.0, step=100.0, value=0.0, key=f"monto_d_{st.session_state.sim_key}")
        dias = st.number_input("¿Para cuántos días?", min_value=0, step=1, value=0, key=f"dias_{st.session_state.sim_key}")
    else:
        monto = st.number_input("Monto a Prestar (S/)", min_value=0.0, step=100.0, value=0.0, key=f"monto_m_{st.session_state.sim_key}")
        num_cuotas = st.number_input("N° de Cuotas", min_value=0, step=1, value=0, key=f"cuo_{st.session_state.sim_key}")

    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        btn_calcular = st.button("🧮 Calcular Simulación", use_container_width=True)
    with col_btn2:
        btn_limpiar = st.button("🔄 Limpiar / Reiniciar", use_container_width=True)

    if btn_limpiar:
        st.session_state.sim_key += 1
        st.rerun()

    if btn_calcular:
        if monto <= 0 or (tipo != "Diario Fijo" and num_cuotas <= 0) or (tipo == "Diario Fijo" and dias <= 0):
            st.warning("⚠️ Por favor, ingresa valores mayores a 0 para poder calcular.")
        else:
            st.write("---")
            st.subheader("👁️ Resultado de tu Simulación")
            
            if tipo == "Diario Fijo":
                interes_gen = (monto / 100) * TASA_DIARIA_POR_CIEN * dias
                total = monto + interes_gen
                
                c1, c2, c3 = st.columns(3)
                c1.metric("Capital", f"S/ {monto:,.2f}")
                c2.metric("Interés Generado", f"S/ {interes_gen:,.2f}")
                c3.metric("TOTAL A PAGAR", f"S/ {total:,.2f}")

            else:
                interes = TASA_FIJA_MENSUAL
                
                if tipo == "Mensual":
                    cuota_fija = calcular_cuota(monto, (interes / 100), num_cuotas)
                    total_pagar = cuota_fija * num_cuotas
                    
                elif tipo == "Semanal":
                    meses_equivalentes = num_cuotas / 4
                    interes_total = monto * (interes / 100) * meses_equivalentes
                    total_pagar = monto + interes_total
                    cuota_fija = total_pagar / num_cuotas

                c1, c2, c3 = st.columns(3)
                c1.metric("Cuota a Pagar", f"S/ {round(cuota_fija, 2):,.2f}")
                c2.metric("Total Intereses", f"S/ {round(total_pagar - monto, 2):,.2f}")
                c3.metric("Total a Pagar", f"S/ {round(total_pagar, 2):,.2f}")

# ==========================================
# 3. PORTAL DEL ADMINISTRADOR
# ==========================================
elif tipo_usuario == "Administrador":
    if "admin_logged" not in st.session_state:
        st.session_state.admin_logged = False

    if not st.session_state.admin_logged:
        st.header("🔒 Acceso Administrador")
        pass_admin = st.text_input("Contraseña", type="password", key="pass_adm")
        if st.button("Ingresar"):
            if pass_admin == "EuricBank2026": 
                st.session_state.admin_logged = True
                st.rerun()
            else:
                st.error("❌ Contraseña incorrecta")
        st.stop()

    menu = st.sidebar.selectbox("Ir a:", ["Clientes", "Nuevo Préstamo", "Cronograma y Pagos", "Cartera Vencida", "Inversionistas", "Reportes de Ganancia"])
    
    # 1. CLIENTES
    if menu == "Clientes":
        st.header("👥 Clientes")
        
        if "form_key" not in st.session_state:
            st.session_state.form_key = 0

        with st.form(f"nuevo_cliente_{st.session_state.form_key}"):
            col1, col2 = st.columns(2)
            with col1:
                dni = st.text_input("DNI")
                nombres = st.text_input("Nombres")
            with col2:
                telefono = st.text_input("Teléfono")
                direccion = st.text_input("Dirección")
            if st.form_submit_button("Guardar Cliente"):
                try:
                    supabase.table("clientes").insert({"dni": dni, "nombres": nombres, "telefono": telefono, "direccion": direccion}).execute()
                    st.success("✅ Cliente guardado")
                    st.session_state.form_key += 1
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")

        res = supabase.table("clientes").select("*").execute()
        df_clientes = pd.DataFrame(res.data)
        st.table(df_clientes)

        if len(df_clientes) > 0:
            st.write("---")
            with st.expander("⚙️ Editar o Eliminar un Cliente"):
                cliente_sel = st.selectbox("Selecciona el cliente", df_clientes['nombres'])
                row_cli = df_clientes[df_clientes['nombres'] == cliente_sel].iloc[0]
                
                with st.form("editar_cliente_form"):
                    e_dni = st.text_input("DNI", value=row_cli['dni'])
                    e_nombres = st.text_input("Nombres", value=row_cli['nombres'])
                    e_telefono = st.text_input("Teléfono", value=row_cli['telefono'] if row_cli['telefono'] else "")
                    e_direccion = st.text_input("Dirección", value=row_cli['direccion'] if row_cli['direccion'] else "")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.form_submit_button("💾 Guardar Cambios"):
                            supabase.table("clientes").update({
                                "dni": e_dni, "nombres": e_nombres, "telefono": e_telefono, "direccion": e_direccion
                            }).eq("id", row_cli['id']).execute()
                            st.success("Cliente actualizado")
                            st.rerun()
                    with col2:
                        if st.form_submit_button("🗑️ Eliminar Cliente"):
                            supabase.table("clientes").delete().eq("id", row_cli['id']).execute()
                            st.error("Cliente eliminado.")
                            st.rerun()

    # 2. NUEVO PRÉSTAMO
    elif menu == "Nuevo Préstamo":
        st.header("📝 Nuevo Préstamo")
        res_cli = supabase.table("clientes").select("*").execute()
        clientes = pd.DataFrame(res_cli.data)
        
        if len(clientes) == 0:
            st.warning("⚠️ Registra un cliente primero.")
        else:
            if "prestamo_key" not in st.session_state:
                st.session_state.prestamo_key = 0

            clientes['opcion'] = clientes['nombres'] + " - " + clientes['dni']
            cliente_sel = st.selectbox("Cliente", clientes['opcion'], key=f"cli_{st.session_state.prestamo_key}")
            cliente_id = int(clientes[clientes['opcion'] == cliente_sel]['id'].values[0])
            
            fecha_inicio = st.date_input("📅 Fecha de Desembolso", date.today(), key=f"fecha_{st.session_state.prestamo_key}")
            tipo = st.selectbox("Modalidad", ["Diario Fijo", "Mensual", "Semanal"], key=f"tipo_{st.session_state.prestamo_key}")

            if tipo == "Diario Fijo":
                monto = st.number_input("Monto Prestado (S/)", min_value=10.0, step=100.0, key=f"monto_{st.session_state.prestamo_key}")
                interes = st.number_input("Interés Diario (S/ por cada 100)", min_value=0.10, value=0.50, key=f"int_{st.session_state.prestamo_key}")
                num_cuotas = 1
                
                dias_preview = (date.today() - fecha_inicio).days
                if dias_preview < 0: dias_preview = 0
                total_pagar = monto + ((monto / 100) * interes * dias_preview)
                st.info(f"El cobro diario es automático. Al día de hoy ({dias_preview} días) la deuda sería: S/ {total_pagar:,.2f}")
                cuota_fija = monto
                
            else:
                col1, col2 = st.columns(2)
                with col1:
                    monto = st.number_input("Monto Prestado (S/)", min_value=10.0, step=100.0, key=f"monto2_{st.session_state.prestamo_key}")
                with col2:
                    interes = st.number_input("Interés Mensual (%)", min_value=0.0, key=f"int2_{st.session_state.prestamo_key}")
                
                num_cuotas = st.number_input("N° de Cuotas", min_value=1, key=f"cuo_{st.session_state.prestamo_key}")

                if tipo == "Mensual":
                    cuota_fija = calcular_cuota(monto, (interes / 100), num_cuotas)
                    total_pagar = cuota_fija * num_cuotas
                
                elif tipo == "Semanal":
                    meses_equivalentes = num_cuotas / 4
                    interes_total = monto * (interes / 100) * meses_equivalentes
                    total_pagar = monto + interes_total
                    cuota_fija = total_pagar / num_cuotas

                st.write("---")
                st.subheader("👁️ Vista Previa del Cálculo")
                c1, c2, c3 = st.columns(3)
                c1.metric("Cuota a Pagar", f"S/ {round(cuota_fija, 2):,.2f}")
                c2.metric("Total Intereses", f"S/ {round(total_pagar - monto, 2):,.2f}")
                c3.metric("Total a Pagar", f"S/ {round(total_pagar, 2):,.2f}")

            submit_prestamo = st.button("Generar Préstamo")

            if submit_prestamo:
                res_p = supabase.table("prestamos").insert({
                    "cliente_id": cliente_id, "monto": monto, "interes": interes, 
                    "num_cuotas": num_cuotas, "frecuencia": tipo, "fecha_inicio": str(fecha_inicio)
                }).execute()
                prestamo_id = res_p.data[0]['id']
                
                if tipo == "Diario Fijo":
                    supabase.table("cuotas").insert({"prestamo_id": prestamo_id, "numero": 1, "monto": monto, "fecha_vence": str(fecha_inicio)}).execute()
                
                elif tipo == "Mensual":
                    for i in range(1, int(num_cuotas)+1):
                        fv = fecha_inicio + relativedelta(months=i)
                        supabase.table("cuotas").insert({
                            "prestamo_id": prestamo_id, "numero": i, "monto": round(cuota_fija, 2), "fecha_vence": str(fv)
                        }).execute()
                
                elif tipo == "Semanal":
                    for i in range(1, int(num_cuotas)+1):
                        fv = fecha_inicio + relativedelta(weeks=i)
                        supabase.table("cuotas").insert({
                            "prestamo_id": prestamo_id, "numero": i, "monto": round(cuota_fija, 2), "fecha_vence": str(fv)
                        }).execute()
                
                st.success("✅ Préstamo registrado exitosamente.")
                st.session_state.prestamo_key += 1 
                st.rerun()

        # 3. CRONOGRAMA Y PAGOS (HISTORIAL POR CLIENTE)
    elif menu == "Cronograma y Pagos":
        st.header("📅 Estado de Cuentas por Cliente")

        # Traemos todos los clientes que tengan al menos un préstamo
        res_p_all = supabase.table("prestamos").select(
            "*, clientes(id, nombres, dni, telefono)"
        ).execute()
        prestamos_all = pd.DataFrame(res_p_all.data)

        if len(prestamos_all) == 0:
            st.info("Aún no hay préstamos registrados.")
        else:
            # Construimos lista única de clientes (con o sin préstamos activos)
            clientes_unicos = (
                prestamos_all[['clientes']]
                .assign(
                    cliente_id=lambda d: d['clientes'].apply(lambda x: x['id']),
                    nombre=lambda d: d['clientes'].apply(lambda x: x['nombres']),
                    dni=lambda d: d['clientes'].apply(lambda x: x['dni']),
                )
                .drop(columns=['clientes'])
                .drop_duplicates(subset=['cliente_id'])
                .sort_values('nombre')
            )

            clientes_unicos['opcion'] = (
                clientes_unicos['nombre'] + " - DNI: " + clientes_unicos['dni'].astype(str)
            )

            cliente_sel = st.selectbox("👤 Selecciona un Cliente", clientes_unicos['opcion'])
            cliente_row = clientes_unicos[clientes_unicos['opcion'] == cliente_sel].iloc[0]
            cliente_id = int(cliente_row['cliente_id'])

            # Info del cliente
            st.markdown(f"### 👤 {cliente_row['nombre']}  ·  DNI: {cliente_row['dni']}")
            st.write("---")

            # Traemos TODOS los préstamos de ese cliente
            res_p_cli = supabase.table("prestamos").select("*").eq(
                "cliente_id", cliente_id
            ).order("fecha_inicio", desc=True).execute()
            prestamos_cli = pd.DataFrame(res_p_cli.data)

            if len(prestamos_cli) == 0:
                st.info("Este cliente no tiene préstamos registrados.")
            else:
                hoy = date.today()

                # ---- RESUMEN GLOBAL DEL CLIENTE ----
                total_prestado = 0.0
                total_pagado = 0.0
                total_pendiente = 0.0
                total_vencido = 0.0

                # Precalculamos para el resumen
                for _, p in prestamos_cli.iterrows():
                    total_prestado += float(p['monto'])

                    if p['frecuencia'] == "Diario Fijo":
                        deuda_hoy, dias, _ = calcular_deuda_diaria(
                            p['monto'], p['interes'], p['fecha_inicio']
                        )
                        if p['estado'] == 'pagado':
                            total_pagado += deuda_hoy  # aproximado, ya se saldó
                        else:
                            total_pendiente += deuda_hoy
                            if dias > 0:
                                total_vencido += deuda_hoy
                    else:
                        res_c = supabase.table("cuotas").select("*").eq(
                            "prestamo_id", p['id']
                        ).execute()
                        for c in res_c.data:
                            m = float(c['monto'])
                            if c['estado'] == 'pagado':
                                total_pagado += m
                            else:
                                total_pendiente += m
                                f_v = datetime.strptime(
                                    str(c['fecha_vence']), '%Y-%m-%d'
                                ).date()
                                if (hoy - f_v).days > 0:
                                    total_vencido += m

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Capital Prestado", f"S/ {total_prestado:,.2f}")
                c2.metric("Pagado", f"S/ {total_pagado:,.2f}")
                c3.metric("Pendiente", f"S/ {total_pendiente:,.2f}")
                c4.metric("Vencido", f"S/ {total_vencido:,.2f}")

                st.write("---")

                # ---- HISTORIAL DETALLADO POR PRÉSTAMO ----
                for _, p in prestamos_cli.iterrows():
                    estado_prestamo = p['estado'].upper()
                    icono = "🟢" if estado_prestamo == "ACTIVO" else "✅"
                    titulo = (
                        f"{icono} Préstamo #{p['id']} · {p['frecuencia']} · "
                        f"Inicio: {p['fecha_inicio']} · "
                        f"Capital: S/ {float(p['monto']):,.2f} · Estado: {estado_prestamo}"
                    )

                    with st.expander(titulo, expanded=(estado_prestamo == "ACTIVO")):
                        # Botón para eliminar el préstamo
                        if st.button(
                            f"🗑️ Eliminar Préstamo #{p['id']}",
                            key=f"del_p_{p['id']}"
                        ):
                            supabase.table("prestamos").delete().eq(
                                "id", p['id']
                            ).execute()
                            st.success(f"Préstamo #{p['id']} eliminado.")
                            st.rerun()

                        # --- PRÉSTAMO DIARIO FIJO ---
                        if p['frecuencia'] == "Diario Fijo":
                            deuda, dias, interes_gen = calcular_deuda_diaria(
                                p['monto'], p['interes'], p['fecha_inicio']
                            )
                            d1, d2, d3 = st.columns(3)
                            d1.metric("Capital", f"S/ {float(p['monto']):,.2f}")
                            d2.metric("Interés Generado", f"S/ {interes_gen:,.2f}")
                            d3.metric("TOTAL HOY", f"S/ {deuda:,.2f}")

                            if p['estado'] == 'activo':
                                if st.button(
                                    f"✅ Saldar Deuda del Préstamo #{p['id']}",
                                    key=f"pay_p_{p['id']}"
                                ):
                                    supabase.table("prestamos").update(
                                        {"estado": "pagado"}
                                    ).eq("id", p['id']).execute()
                                    st.success("Deuda saldada.")
                                    st.rerun()
                            else:
                                st.success("Este préstamo ya fue saldado.")

                        # --- PRÉSTAMOS MENSUAL / SEMANAL ---
                        else:
                            res_c = supabase.table("cuotas").select("*").eq(
                                "prestamo_id", p['id']
                            ).order("numero").execute()
                            cuotas = pd.DataFrame(res_c.data)

                            if len(cuotas) == 0:
                                st.info("Este préstamo no tiene cuotas registradas.")
                            else:
                                for _, c in cuotas.iterrows():
                                    col1, col2, col3, col4 = st.columns([1, 2, 2, 2])
                                    col1.write(f"**Cuota {c['numero']}**")
                                    col2.write(f"S/ {float(c['monto']):,.2f}")
                                    col3.write(f"Vence: {c['fecha_vence']}")

                                    if c['estado'] == 'pagado':
                                        col4.success("PAGADO")
                                    else:
                                        f_vence = datetime.strptime(
                                            str(c['fecha_vence']), '%Y-%m-%d'
                                        ).date()
                                        dias_atraso = (hoy - f_vence).days
                                        if dias_atraso > 0:
                                            col4.error(f"⚠️ VENCIDO ({dias_atraso}d)")
                                        else:
                                            col4.info("⏳ Pendiente")

                                        if st.button(
                                            f"💵 Cobrar Cuota {c['numero']} (Préstamo #{p['id']})",
                                            key=f"b_{c['id']}"
                                        ):
                                            supabase.table("cuotas").update(
                                                {"estado": "pagado"}
                                            ).eq("id", c['id']).execute()
                                            st.rerun()

                                # Resumen del préstamo
                                total_p = float(cuotas['monto'].sum())
                                pagado_p = float(
                                    cuotas[cuotas['estado'] == 'pagado']['monto'].sum()
                                )
                                st.caption(
                                    f"Total préstamo: S/ {total_p:,.2f}  ·  "
                                    f"Pagado: S/ {pagado_p:,.2f}  ·  "
                                    f"Saldo: S/ {total_p - pagado_p:,.2f}"
                                )

                    st.write("")
    # 4. CARTERA VENCIDA
    elif menu == "Cartera Vencida":
        st.header("🚨 Cobros en Calle (Préstamos Diarios)")
        res_p = supabase.table("prestamos").select("*, clientes(nombres, telefono)").eq("estado", "activo").eq("frecuencia", "Diario Fijo").execute()
        activos = pd.DataFrame(res_p.data)
        
        if len(activos) == 0: st.info("No hay préstamos diarios activos.")
        else:
            total = 0
            for _, row in activos.iterrows():
                deuda, dias, _ = calcular_deuda_diaria(row['monto'], row['interes'], row['fecha_inicio'])
                if dias >= 0:
                    col1, col2 = st.columns([4, 1])
                    with col1:
                        st.write(f"👤 **{row['clientes']['nombres']}** | Tel: {row['clientes']['telefono']} | Días: {dias} | **Cobrar: S/ {deuda:,.2f}**")
                    with col2:
                        if st.button("🗑️", key=f"del_{row['id']}"):
                            supabase.table("prestamos").delete().eq("id", row['id']).execute()
                            st.rerun()
                    total += deuda
            st.metric("TOTAL A COBRAR EN CALLE", f"S/ {total:,.2f}")

    # 5. INVERSIONISTAS
    elif menu == "Inversionistas":
        st.header("🤝 Inversionistas")
        with st.form("nuevo_inv"):
            col1, col2 = st.columns(2)
            with col1:
                nom = st.text_input("Nombre")
                dni_i = st.text_input("DNI")
            with col2:
                cap = st.number_input("Capital (S/)", min_value=100.0)
                tasa = st.number_input("Tasa Anual (%)", value=10.0)
            f_aporte = st.date_input("Fecha de Aporte", date.today())
            if st.form_submit_button("Guardar"):
                try:
                    supabase.table("inversionistas").insert({"nombres": nom, "dni": dni_i, "capital": cap, "tasa_anual": tasa, "fecha_aporte": str(f_aporte)}).execute()
                    st.success("✅ Guardado")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
        
        res_inv = supabase.table("inversionistas").select("*").eq("estado", "activo").execute()
        df_inv = pd.DataFrame(res_inv.data)

        if len(df_inv) > 0:
            for _, row in df_inv.iterrows():
                hoy = date.today()
                f_ini = datetime.strptime(str(row['fecha_aporte']), '%Y-%m-%d').date()
                dias = (hoy - f_ini).days
                ganancia = row['capital'] * (row['tasa_anual']/100) * (dias/365) if dias > 0 else 0
                
                st.write(f"**{row['nombres']}** | Capital: S/ {row['capital']:,.2f} | Ganancia: S/ {ganancia:,.2f}")
                
                col1, col2 = st.columns(2)
                with col1:
                    if st.button("Pagar Ganancia", key=f"pay_{row['id']}"):
                        supabase.table("inversionistas").update({"fecha_aporte": str(hoy)}).eq("id", row['id']).execute()
                        st.success("Pagado.")
                        st.rerun()

                with st.expander("⚙️ Editar / Eliminar"):
                    with st.form(f"edit_inv_{row['id']}"):
                        ei_nom = st.text_input("Nombre", value=row['nombres'])
                        ei_dni = st.text_input("DNI", value=row['dni'])
                        ei_cap = st.number_input("Capital (S/)", value=float(row['capital']))
                        ei_tasa = st.number_input("Tasa (%)", value=float(row['tasa_anual']))
                        
                        cb1, cb2 = st.columns(2)
                        with cb1:
                            if st.form_submit_button("💾 Guardar Cambios"):
                                supabase.table("inversionistas").update({
                                    "nombres": ei_nom, "dni": ei_dni, "capital": ei_cap, "tasa_anual": ei_tasa
                                }).eq("id", row['id']).execute()
                                st.success("Actualizado.")
                                st.rerun()
                        with cb2:
                            if st.form_submit_button("🗑️ Eliminar"):
                                supabase.table("inversionistas").delete().eq("id", row['id']).execute()
                                st.error("Eliminado.")
                                st.rerun()
                st.divider()

    # 6. REPORTES DE GANANCIA
    elif menu == "Reportes de Ganancia":
        st.header("📊 Reportes de Ganancia")
        st.write("Aquí puedes ver el resumen de todo tu dinero.")
        
        res_p = supabase.table("prestamos").select("*").execute()
        prestamos = pd.DataFrame(res_p.data)
        
        if len(prestamos) == 0:
            st.info("Aún no hay préstamos registrados.")
        else:
            total_prestado = prestamos['monto'].sum()
            
            res_c = supabase.table("cuotas").select("*").execute()
            cuotas = pd.DataFrame(res_c.data)
            
            cuotas_pagadas = cuotas[cuotas['estado'] == 'pagado']
            total_cobrado = cuotas_pagadas['monto'].sum()
            
            ganancia_total = 0
            
            for _, p in prestamos.iterrows():
                if p['frecuencia'] == "Diario Fijo":
                    ganancia_total += (p['monto'] / 100) * p['interes'] * 30
                else:
                    res_cuotas_p = supabase.table("cuotas").select("*").eq("prestamo_id", p['id']).execute()
                    if len(res_cuotas_p.data) > 0:
                        total_pagar_p = sum(c['monto'] for c in res_cuotas_p.data)
                        ganancia_total += (total_pagar_p - p['monto'])

            st.write("---")
            col1, col2, col3 = st.columns(3)
            col1.metric("Capital Prestado (Histórico)", f"S/ {total_prestado:,.2f}")
            col2.metric("Dinero Cobrado (Pagado)", f"S/ {total_cobrado:,.2f}")
            col3.metric("Ganancia por Intereses", f"S/ {ganancia_total:,.2f}", help="Esta es la suma de todos los intereses generados por tus préstamos.")
            
            st.info("Nota: La 'Ganancia por Intereses' es el total que ganarás cuando todos los clientes terminen de pagar sus préstamos (según las condiciones pactadas).")
