import streamlit as st
from groq import Groq
import streamlit.components.v1 as components
import html
import regex as re
import uuid
import json
import base64
import io
from PIL import Image
import pytesseract

from PyPDF2 import PdfReader
from docx import Document

# ===================== CONFIGURACIÓN =====================
st.set_page_config(
    page_title="Chat IA Thyago Meléndez",
    page_icon="🐌",
    layout="centered"
)

# ===================== ESTILOS =====================
st.markdown("""
<style>
body { background-color: #1a2a44; color: #e0e0e0; font-family: "Segoe UI", sans-serif; }
h1 { color: #FFD700; text-align: center; font-weight: 700; }

#chat-scroll { max-height: 70vh; overflow-y: auto; padding-right: 12px; }
#chat-scroll::-webkit-scrollbar { width: 8px; }
#chat-scroll::-webkit-scrollbar-track { background: #162033; }
#chat-scroll::-webkit-scrollbar-thumb { background: #4a7c59; border-radius: 4px; }

.stButton > button {
    background-color: #8B6F47; color: white; border-radius: 10px;
    padding: 8px 16px; font-weight: 600; border: none;
    box-shadow: 0 2px 5px rgba(0,0,0,0.2);
}
.stButton > button:hover { background-color: #a5855a; }

.welcome {
    text-align: center; background: linear-gradient(135deg, #2b4162, #4a7c59);
    color: white; padding: 20px; border-radius: 16px; margin: 20px 0;
    box-shadow: 0 4px 15px rgba(0,0,0,0.3); font-size: 1.1rem;
}
</style>
""", unsafe_allow_html=True)

# ===================== ESTADO =====================
if "bienvenida_mostrada" not in st.session_state:
    st.session_state.bienvenida_mostrada = False
if "mensajes" not in st.session_state:
    st.session_state.mensajes = []
if "iniciar_trigger" not in st.session_state:
    st.session_state.iniciar_trigger = False

CSS_BURBUJAS = """
<style>
.user-bubble, .assistant-bubble {
    border-radius: 20px; padding: 16px 20px; margin: 8px 0;
    max-width: 75%; line-height: 1.6; font-size: 1rem;
    position: relative; box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    animation: fadeInUp 0.35s forwards;
}
@keyframes fadeInUp { from {opacity:0; transform:translateY(10px);} to {opacity:1; transform:translateY(0);} }

.user-bubble {
    background: linear-gradient(120deg, #4a7c59, #6aa27e);
    color: white; border-bottom-right-radius: 4px; margin-left: auto;
}
.assistant-bubble {
    background: linear-gradient(120deg, #2b4162, #3a5a85);
    color: white; border-bottom-left-radius: 4px; margin-right: auto;
}
.sender { font-size: 0.85rem; font-weight: 600; margin-bottom: 4px; display:flex; align-items:center; gap:8px; }
.sender-user { color: #a8d5ba; }
.sender-assistant { color: #8fb3d9; }

.copy-btn {
    background: none; border: 1px solid rgba(160,216,241,0.25);
    color: #a0d8f1; font-size: 0.8rem; cursor: pointer; float: right;
    margin-top: 3px; padding:6px 10px; border-radius:8px;
    transition: background 0.12s, color 0.12s;
}
.copy-btn:hover { color: #052; background: rgba(255,255,255,0.04); transform: translateY(-1px); }

.subtitle { font-weight: 700; color: #FFD700 !important; font-size: 1.18rem; margin: 10px 0 6px 0; }
.normal-text { margin: 4px 0; color: #e0e0e0; }
</style>
"""

# ===================== UTILIDADES =====================
def formatear_texto(texto):
    texto = "" if texto is None else str(texto)
    texto = html.escape(texto)
    texto = texto.replace("\n", "<br>")
    return texto

def mensaje_asistente(texto):
    texto_html = formatear_texto(texto)
    js_texto = json.dumps(texto)
    btn_id = f"copy-{uuid.uuid4().hex}"
    return f"""
    {CSS_BURBUJAS}
    <div class="sender sender-assistant">🐌 <span class="sender-assistant">Asistente:</span></div>
    <div class="assistant-bubble">
        {texto_html}
        <button class="copy-btn" id="{btn_id}">Copiar</button>
    </div>
    <script>
    const btn = document.getElementById("{btn_id}");
    btn.addEventListener('click', async () => {{
        try {{
            await navigator.clipboard.writeText({js_texto});
            btn.textContent = "✅ Copiado";
            setTimeout(()=>btn.textContent="Copiar",1200);
        }} catch(e) {{
            alert('No se pudo copiar automáticamente');
        }}
    }});
    </script>
    """

def mensaje_usuario(texto):
    texto_html = formatear_texto(texto)
    return f"""
    {CSS_BURBUJAS}
    <div class="sender sender-user">🤠 <span class="sender-user">Tú:</span></div>
    <div class="user-bubble">{texto_html}</div>
    """

# ===================== CLIENTE =====================
@st.cache_resource
def get_client():
    try:
        return Groq(api_key=st.secrets["CLAVE_API"])
    except Exception:
        st.error("Error: Clave API no encontrada.")
        st.stop()

# ===================== LECTURA DE ARCHIVOS =====================
def leer_contenido_archivo(archivo):
    nombre = archivo.name.lower()
    contenido = ""

    try:
        if nombre.endswith(".txt"):
            contenido = archivo.read().decode("utf-8", errors="ignore")
        elif nombre.endswith(".pdf"):
            reader = PdfReader(archivo)
            for page in reader.pages:
                contenido += page.extract_text() + "\n"
        elif nombre.endswith(".csv"):
            contenido = archivo.read().decode("utf-8", errors="ignore")[:5000]
        elif nombre.endswith(".docx"):
            doc = Document(archivo)
            contenido = "\n".join([p.text for p in doc.paragraphs])
        else:
            contenido = "(Formato no soportado para resumen automático.)"
    except Exception as e:
        contenido = f"(Error al leer archivo: {e})"
    return contenido[:10000]

# ===================== OCR EN IMÁGENES =====================
def extraer_texto_imagen(img_bytes):
    try:
        image = Image.open(io.BytesIO(img_bytes))
        texto = pytesseract.image_to_string(image, lang="spa+eng")
        return texto.strip()
    except Exception as e:
        return f"(Error al leer texto en imagen: {e})"

# ===================== INTERFAZ =====================
st.title("🐌 Chat IA de Thyago Meléndez")

if not st.session_state.bienvenida_mostrada:
    st.markdown("""
    <div class="welcome">
        <h3>🐌 ¡Hola! Soy tu asistente IA</h3>
        <p>Podés escribirme o subir un archivo o imagen, y te diré qué dice o te lo resumiré.</p>
        <p><em>— Thyago Meléndez</em></p>
    </div>
    """, unsafe_allow_html=True)

if not st.session_state.bienvenida_mostrada:
    nombre_input = st.text_input("¿Cuál es tu nombre?", placeholder="Escribe aquí...")
    if st.button("Iniciar Chat") or (nombre_input.strip() and st.session_state.iniciar_trigger):
        if nombre_input.strip():
            st.session_state.bienvenida_mostrada = True
            st.session_state.nombre_usuario = nombre_input.strip()
            st.success(f"¡Hola {nombre_input}! Listo para charlar.")
        else:
            st.warning("Escribe un nombre primero.")

# ===================== SIDEBAR =====================
if st.session_state.bienvenida_mostrada:
    with st.sidebar:
        st.header("Configuración")
        modelo = st.selectbox("Modelo", [
            'llama-3.1-8b-instant',
            'llama-3.3-70b-versatile',
            'deepseek-r1-distill-llama-70b'
        ], index=0)
        temp = st.slider("Creatividad", 0.0, 1.0, 0.7)

# ===================== CHAT =====================
if st.session_state.bienvenida_mostrada:
    st.subheader("Conversación")
    chat_container = st.container()

    with chat_container:
        for msg in st.session_state.mensajes:
            if msg["role"] == "user":
                components.html(mensaje_usuario(msg["content"]), height=120, scrolling=False)
                if "imagen_data" in msg:
                    st.image(msg["imagen_data"], caption="📸 Imagen enviada", use_container_width=True)
            else:
                components.html(mensaje_asistente(msg["content"]), height=200, scrolling=False)

    prompt = st.chat_input("Escribe tu mensaje aquí...")

    # ===== SUBIDA DE ARCHIVOS =====
    with st.expander("📎 Adjuntar archivos o imágenes"):
        col1, col2 = st.columns(2)
        with col1:
            archivo = st.file_uploader("Sube un archivo", type=["txt", "pdf", "csv", "docx", "png", "jpg", "jpeg"])
        with col2:
            foto = st.camera_input("Toma una foto")

        if archivo is not None:
            contenido = leer_contenido_archivo(archivo)
            resumen_prompt = f"Resumí o explicá el contenido de este archivo llamado {archivo.name}:\n\n{contenido}"
            with st.spinner("Leyendo archivo..."):
                try:
                    client = get_client()
                    response = client.chat.completions.create(
                        model=modelo,
                        messages=[{"role": "user", "content": resumen_prompt}],
                        temperature=temp,
                        max_tokens=800
                    )
                    resumen = response.choices[0].message.content
                except Exception as e:
                    resumen = f"Error al resumir archivo: {e}"

            st.session_state.mensajes.append({"role": "user", "content": f"[Archivo subido: {archivo.name}]"})
            st.session_state.mensajes.append({"role": "assistant", "content": resumen})
            st.success(f"Archivo '{archivo.name}' procesado ✅")

        if foto is not None:
            bytes_foto = foto.getvalue()
            texto_detectado = extraer_texto_imagen(bytes_foto)

            if texto_detectado:
                resumen_prompt = f"Analizá y explicá el texto detectado en la imagen:\n\n{texto_detectado}"
                with st.spinner("Leyendo texto en imagen..."):
                    try:
                        client = get_client()
                        response = client.chat.completions.create(
                            model=modelo,
                            messages=[{"role": "user", "content": resumen_prompt}],
                            temperature=temp,
                            max_tokens=800
                        )
                        resumen = response.choices[0].message.content
                    except Exception as e:
                        resumen = f"Error al analizar imagen: {e}"

                st.session_state.mensajes.append({"role": "user", "content": "[Foto enviada 📸]", "imagen_data": bytes_foto})
                st.session_state.mensajes.append({"role": "assistant", "content": resumen})
                st.success("Imagen procesada y analizada ✅")

    # ===== MENSAJE NORMAL =====
    if prompt:
        st.session_state.mensajes.append({"role": "user", "content": prompt})
        components.html(mensaje_usuario(prompt), height=120, scrolling=False)

        with st.spinner("Pensando..."):
            try:
                client = get_client()
                response = client.chat.completions.create(
                    model=modelo,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temp,
                    max_tokens=1000
                )
                respuesta = response.choices[0].message.content
            except Exception as e:
                respuesta = f"Error: {e}"

        st.session_state.mensajes.append({"role": "assistant", "content": respuesta})
        components.html(mensaje_asistente(respuesta), height=200, scrolling=False)
