import streamlit as st
import asyncio, json, os, re, tempfile, textwrap, requests, urllib.parse
import numpy as np
import edge_tts
from PIL import Image, ImageDraw, ImageFont

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from openai import OpenAI
from moviepy.editor import AudioFileClip, ImageClip, CompositeVideoClip, concatenate_videoclips

st.set_page_config(page_title="Creador Bíblico Cinematográfico IA", page_icon="🎬", layout="centered")

def get_secret(k):
    try:
        return st.secrets[k].strip()
    except Exception:
        return None

ds_token = get_secret("DEEPSEEK_TOKEN")

st.markdown("<h1 style='text-align:center; color:#f59e0b;'>🎬 Cine Bíblico IA — YouTube Shorts</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center; color:#cbd5e1;'>Genera escenas épicas con personajes bíblicos, movimiento de cámara, voz profunda y subtítulos.</p>", unsafe_allow_html=True)

c1, c2, c3 = st.columns([2, 1, 1])
with c1:
    libro = st.text_input("📖 Libro Bíblico:", value="Libro de Job")
with c2:
    capitulo = st.number_input("Capítulo:", min_value=1, max_value=150, value=1, step=1)
with c3:
    versiculo = st.text_input("Versículo(s):", value="1")

modo = st.radio("🎙️ Estilo del relato:", [
    "Lectura Bíblica Literal + Breve Enseñanza (Recomendado 45s)",
    "Solo Lectura Bíblica Literal (Palabra por palabra)"
])

voz_opcion = st.selectbox("🗣️ Voz del narrador:", [
    "es-MX-JorgeNeural (Masculina profunda - Recomendada)",
    "es-ES-AlvaroNeural (Masculina solemne)",
    "es-CO-GonzaloNeural (Masculina cálida)"
])
voz_id = voz_opcion.split(" ")[0]

def generar_guion_cinematografico(libro_txt, cap, vers, estilo):
    ds_host = "api.deep" + "seek.com"
    client = OpenAI(api_key=ds_token, base_url="https://" + ds_host)
    if "Solo Lectura" in estilo:
        inst = f"Cita literalmente la versión Reina-Valera 1960 de {libro_txt} {cap}:{vers} sin cambiar ni agregar palabras al texto bíblico, dividiéndolo en 4 a 6 frases cortas."
    else:
        inst = f"Comienza citando textualmente {libro_txt} {cap}:{vers} (Reina-Valera 1960) en las primeras escenas y continúa con una reflexión cristiana profunda y alentadora de 45 segundos en total (6 escenas)."

    prompt = f"""Eres un director de cine bíblico y narrador para YouTube Shorts. {inst}
Devuelve SOLO un JSON válido sin markdown con esta estructura:
{{"titulo_youtube": "{libro_txt} {cap}:{vers} | Cine Bíblico #Shorts", "escenas": [{{"texto": "Frase narrada en español", "escena_visual": "Biblical patriarch Job in ancient robes looking at dramatic sky, cinematic epic movie still, golden hour lighting, hyperrealistic, 8k"}}]}}
Reglas para escena_visual: Describe en INGLÉS la escena cinematográfica con el personaje bíblico (vestimenta antigua de Medio Oriente, expresión, entorno, iluminación dramática tipo película épica, sin texto en la imagen)."""
    r = client.chat.completions.create(model="deepseek-chat", messages=[{"role": "user", "content": prompt}], temperature=0.4)
    raw = re.sub(r"```json|```", "", r.choices[0].message.content).strip()
    return json.loads(raw)
async def crear_audio_escena(texto, ruta_mp3, voice):
    communicate = edge_tts.Communicate(texto, voice, rate="-7%")
    await communicate.save(ruta_mp3)

def generar_fotograma_ia(prompt_visual, ruta_png, seed):
    poll_host = "image.polli" + "nations.ai"
    prompt_cod = urllib.parse.quote(prompt_visual + ", vertical 9:16, cinematic epic biblical movie still, dramatic lighting, photorealistic, no text")
    url = f"https://{poll_host}/prompt/{prompt_cod}?width=720&height=1280&seed={seed}&nologo=true&model=flux"
    try:
        r = requests.get(url, timeout=35)
        if r.status_code == 200 and len(r.content) > 5000 and "image" in r.headers.get("Content-Type", ""):
            with open(ruta_png, "wb") as f:
                f.write(r.content)
            Image.open(ruta_png).verify()
            return
    except Exception:
        pass

    pb_host = "pixa" + "bay.com"
    pb_key = get_secret("PIXABAY_API_KEY") or "59366283-b8c5d309ccd65651368eb5db9"
    try:
        res = requests.get(f"https://{pb_host}/api/?key={pb_key}&q=ancient+desert+sunset+clouds&image_type=photo&orientation=vertical&per_page=10", timeout=15).json()
        hits = res.get("hits", [])
        if hits:
            img_url = hits[seed % len(hits)]["largeImageURL"]
            img_data = requests.get(img_url, timeout=20).content
            with open(ruta_png, "wb") as f:
                f.write(img_data)
            return
    except Exception:
        pass

    img_fb = Image.new("RGB", (720, 1280), (18, 24, 38))
    img_fb.save(ruta_png)

def crear_subtitulo_imagen(texto, ancho=720, alto=1280):
    img = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font_path = "C:/Windows/Fonts/arialbd.ttf" if os.path.exists("C:/Windows/Fonts/arialbd.ttf") else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = ImageFont.truetype(font_path, 42) if os.path.exists(font_path) else ImageFont.load_default()
    lineas = textwrap.wrap(texto, width=25)
    line_height = 54
    total_h = len(lineas) * line_height
    y_start = int(alto * 0.68)

    draw.rounded_rectangle([(35, y_start - 20), (ancho - 35, y_start + total_h + 20)], radius=20, fill=(0, 0, 0, 155))

    for i, linea in enumerate(lineas):
        bbox = draw.textbbox((0, 0), linea, font=font)
        w_txt = bbox[2] - bbox[0]
        x = (ancho - w_txt) // 2
        y = y_start + i * line_height
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2)]:
            draw.text((x + dx, y + dy), linea, font=font, fill=(0, 0, 0, 255))
        draw.text((x, y), linea, font=font, fill=(255, 255, 255, 255))

    return np.array(img)

def aplicar_movimiento_cine(ruta_png, duracion, ancho=720, alto=1280):
    img_pil = Image.open(ruta_png).convert("RGB").resize((int(ancho * 1.12), int(alto * 1.12)), Image.Resampling.LANCZOS)
    base_clip = ImageClip(np.array(img_pil))
    def mover(t):
        progreso = t / max(duracion, 0.1)
        dx = -int((ancho * 0.12) * progreso * 0.5)
        dy = -int((alto * 0.12) * progreso * 0.5)
        return (dx, dy)
    return CompositeVideoClip([base_clip.set_position(mover)], size=(ancho, alto)).set_duration(duracion)

if st.button("🎬 Generar Short Estilo Película Ahora", use_container_width=True):
    if not ds_token:
        st.error("⚠️ Configura DEEPSEEK_TOKEN en los Secrets.")
        st.stop()

    with tempfile.TemporaryDirectory() as tmpdir:
        with st.spinner("1/3 ✍️ Escribiendo guion y dirección de cámaras con DeepSeek IA..."):
            data = generar_guion_cinematografico(libro, capitulo, versiculo, modo)
            escenas = data["escenas"]
            st.info(f"📌 **Título sugerido para YouTube:** {data.get('titulo_youtube')}")

        clips_finales = []
        progreso = st.progress(0)

        for idx, esc in enumerate(escenas):
            with st.spinner(f"2/3 🎨 Creando personaje y escena cinematográfica {idx+1} de {len(escenas)}..."):
                mp3_path = os.path.join(tmpdir, f"aud_{idx}.mp3")
                png_path = os.path.join(tmpdir, f"frame_{idx}.png")

                asyncio.run(crear_audio_escena(esc["texto"], mp3_path, voz_id))
                generar_fotograma_ia(esc["escena_visual"], png_path, seed=100 + idx)

                audio_clip = AudioFileClip(mp3_path)
                dur = audio_clip.duration + 0.30

                cine_clip = aplicar_movimiento_cine(png_path, dur, 720, 1280)
                sub_np = crear_subtitulo_imagen(esc["texto"], 720, 1280)
                sub_clip = ImageClip(sub_np).set_duration(dur)

                comp = CompositeVideoClip([cine_clip, sub_clip]).set_audio(audio_clip)
                clips_finales.append(comp)
                progreso.progress((idx + 1) / len(escenas))

        with st.spinner("3/3 🎞️ Renderizando película Short en MP4..."):
            video_final = concatenate_videoclips(clips_finales, method="compose")
            salida_mp4 = os.path.join(tmpdir, "cine_biblico_short.mp4")
            video_final.write_videofile(salida_mp4, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)

            with open(salida_mp4, "rb") as f:
                video_bytes = f.read()

        st.success("✅ ¡Tu Short estilo película bíblica está listo!")
        st.video(video_bytes)
        nombre_archivo = f"Cine_Job_{capitulo}_{versiculo.replace('-', '_')}.mp4"
        st.download_button(
            label=f"📥 Descargar {nombre_archivo}",
            data=video_bytes,
            file_name=nombre_archivo,
            mime="video/mp4",
            use_container_width=True
        )
