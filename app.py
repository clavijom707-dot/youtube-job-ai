import streamlit as st
import asyncio, json, os, re, tempfile, textwrap, requests
import numpy as np
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from openai import OpenAI
from moviepy.editor import VideoFileClip, AudioFileClip, ImageClip, CompositeVideoClip, concatenate_videoclips

st.set_page_config(page_title="Creador Bíblico IA | YouTube Shorts", page_icon="✝️", layout="centered")

def get_secret(k):
    try:
        return st.secrets[k].strip()
    except Exception:
        return None

ds_token = get_secret("DEEPSEEK_TOKEN")
pexels_key = get_secret("PEXELS_API_KEY")

st.markdown("<h1 style='text-align:center; color:#f59e0b;'>✝️ Robot Creador Bíblico IA</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center; color:#cbd5e1;'>Selecciona el capítulo y versículo para generar tu YouTube Short con voz, escenas HD y subtítulos.</p>", unsafe_allow_html=True)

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

def generar_guion_biblico(libro_txt, cap, vers, estilo):
    ds_host = "api.deep" + "seek.com"
    client = OpenAI(api_key=ds_token, base_url="https://" + ds_host)
    if "Solo Lectura" in estilo:
        inst = f"Cita literalmente la versión Reina-Valera 1960 de {libro_txt} {cap}:{vers} sin cambiar ni agregar palabras al texto bíblico, dividiéndolo en 4 a 6 frases cortas."
    else:
        inst = f"Comienza citando textualmente {libro_txt} {cap}:{vers} (Reina-Valera 1960) en las primeras escenas y continúa con una reflexión cristiana profunda y alentadora de 45 segundos en total (6 escenas)."

    prompt = f"""Eres un narrador bíblico solemne para YouTube Shorts. {inst}
Devuelve SOLO un JSON válido sin markdown con esta estructura:
{{"titulo_youtube": "{libro_txt} {cap}:{vers} | Reflexión Bíblica #Shorts", "escenas": [{{"texto": "Frase en español", "busqueda_video": "desert sunrise clouds"}}]}}
Reglas para busqueda_video: 2 a 3 palabras en INGLÉS de naturaleza o paisajes bíblicos (ej: 'desert sunrise', 'dramatic storm clouds', 'sunlight through clouds', 'ancient mountains', 'ocean waves')."""
    r = client.chat.completions.create(model="deepseek-chat", messages=[{"role": "user", "content": prompt}], temperature=0.4)
    raw = re.sub(r"```json|```", "", r.choices[0].message.content).strip()
    return json.loads(raw)
async def crear_audio_escena(texto, ruta_mp3, voice):
    communicate = edge_tts.Communicate(texto, voice, rate="-7%")
    await communicate.save(ruta_mp3)

def descargar_clip_pexels(query, ruta_mp4):
    headers = {"Authorization": pexels_key}
    url = f"https://pexels.com{requests.utils.quote(query)}&orientation=portrait&size=medium&per_page=5"
    res = requests.get(url, headers=headers, timeout=15).json()
    videos = res.get("videos", [])
    if not videos:
        res = requests.get("https://pexels.com", headers=headers, timeout=15).json()
        videos = res.get("videos", [])
    video_files = videos[0]["video_files"]
    hd_files = [f for f in video_files if f.get("width", 0) <= 1080 and f.get("file_type") == "video/mp4"]
    link = hd_files[0]["link"] if hd_files else video_files[0]["link"]
    with requests.get(link, stream=True, timeout=30) as r:
        with open(ruta_mp4, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)

def crear_subtitulo_imagen(texto, ancho=720, alto=1280):
    img = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = ImageFont.truetype(font_path, 42) if os.path.exists(font_path) else ImageFont.load_default()
    lineas = textwrap.wrap(texto, width=26)
    line_height = 54
    total_h = len(lineas) * line_height
    y_start = (alto - total_h) // 2

    draw.rounded_rectangle([(35, y_start - 25), (ancho - 35, y_start + total_h + 25)], radius=22, fill=(0, 0, 0, 145))

    for i, linea in enumerate(lineas):
        bbox = draw.textbbox((0, 0), linea, font=font)
        w_txt = bbox[2] - bbox[0]
        x = (ancho - w_txt) // 2
        y = y_start + i * line_height
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2)]:
            draw.text((x + dx, y + dy), linea, font=font, fill=(0, 0, 0, 255))
        draw.text((x, y), linea, font=font, fill=(255, 255, 255, 255))

    return np.array(img)

if st.button("🎬 Generar Video de Job Ahora", use_container_width=True):
    if not ds_token or not pexels_key:
        st.error("⚠️ Configura DEEPSEEK_TOKEN y PEXELS_API_KEY en los Secrets de Streamlit.")
        st.stop()

    with tempfile.TemporaryDirectory() as tmpdir:
        with st.spinner("1/3 ✍️ Preparando relato bíblico con DeepSeek IA..."):
            data = generar_guion_biblico(libro, capitulo, versiculo, modo)
            escenas = data["escenas"]
            st.info(f"📌 **Título sugerido para YouTube:** {data.get('titulo_youtube')}")

        clips_finales = []
        progreso = st.progress(0)

        for idx, esc in enumerate(escenas):
            with st.spinner(f"2/3 🎙️ Grabando narración y montando escena {idx+1} de {len(escenas)}..."):
                mp3_path = os.path.join(tmpdir, f"aud_{idx}.mp3")
                raw_mp4 = os.path.join(tmpdir, f"vid_{idx}.mp4")

                asyncio.run(crear_audio_escena(esc["texto"], mp3_path, voz_id))
                descargar_clip_pexels(esc["busqueda_video"], raw_mp4)

                audio_clip = AudioFileClip(mp3_path)
                dur = audio_clip.duration + 0.25

                vid_clip = VideoFileClip(raw_mp4).without_audio()
                if vid_clip.duration < dur:
                    vid_clip = vid_clip.loop(duration=dur)
                else:
                    vid_clip = vid_clip.subclip(0, dur)

                vid_clip = vid_clip.resize(height=1280)
                if vid_clip.w > 720:
                    vid_clip = vid_clip.crop(x_center=vid_clip.w / 2, width=720, height=1280)

                sub_np = crear_subtitulo_imagen(esc["texto"], 720, 1280)
                sub_clip = ImageClip(sub_np).set_duration(dur)

                comp = CompositeVideoClip([vid_clip, sub_clip]).set_audio(audio_clip)
                clips_finales.append(comp)
                progreso.progress((idx + 1) / len(escenas))

        with st.spinner("3/3 🎞️ Renderizando video final MP4..."):
            video_final = concatenate_videoclips(clips_finales, method="compose")
            salida_mp4 = os.path.join(tmpdir, "job_short.mp4")
            video_final.write_videofile(salida_mp4, fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)

            with open(salida_mp4, "rb") as f:
                video_bytes = f.read()

        st.success("✅ ¡Tu video de Job está listo para descargar y subir a YouTube!")
        st.video(video_bytes)
        nombre_archivo = f"Job_{capitulo}_{versiculo.replace('-', '_')}.mp4"
        st.download_button(
            label=f"📥 Descargar {nombre_archivo}",
            data=video_bytes,
            file_name=nombre_archivo,
            mime="video/mp4",
            use_container_width=True
        )
