import os, json, re, asyncio, textwrap, datetime, requests, urllib.parse
import numpy as np
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from openai import OpenAI
from moviepy.editor import AudioFileClip, ImageClip, CompositeVideoClip, concatenate_videoclips

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

PLAN_30_DIAS = [
    (1, "1-3"), (1, "4-5"), (1, "6-8"), (1, "9-12"), (1, "13-19"), (1, "20-22"),
    (2, "1-6"), (2, "7-10"), (2, "11-13"), (3, "1-10"), (3, "11-26"), (4, "1-11"),
    (4, "12-21"), (5, "1-16"), (5, "17-27"), (6, "1-13"), (6, "14-30"), (7, "1-10"),
    (7, "11-21"), (8, "1-10"), (8, "11-22"), (9, "1-14"), (9, "15-35"), (10, "1-12"),
    (10, "13-22"), (11, "1-12"), (11, "13-20"), (12, "1-12"), (12, "13-25"), (13, "1-15"),
    (13, "16-28"), (14, "1-12"), (14, "13-22"), (15, "1-16"), (16, "1-14"), (16, "15-22"),
    (17, "1-16"), (18, "1-21"), (19, "1-20"), (19, "21-29"), (20, "1-15"), (21, "1-16"),
    (22, "21-30"), (23, "1-12"), (24, "1-14"), (25, "1-6"), (26, "1-14"), (27, "1-12"),
    (28, "12-28"), (29, "1-17"), (30, "16-31"), (31, "1-15"), (32, "1-14"), (33, "14-30"),
    (36, "22-33"), (38, "1-18"), (38, "19-41"), (40, "1-14"), (42, "1-6"), (42, "10-17")
]

ds_token = os.environ.get("DEEPSEEK_TOKEN", "").strip()
os.makedirs("salida_videos", exist_ok=True)
estado_file = "progreso_serie.json"

idx = 0
if os.path.exists(estado_file):
    with open(estado_file, "r", encoding="utf-8") as f:
        idx = json.load(f).get("indice", 0)

if idx >= len(PLAN_30_DIAS):
    print("Serie de 30 dias completada.")
    exit()

cap, vers = PLAN_30_DIAS[idx]
dia = (idx // 2) + 1
turno = "Manana_0630" if idx % 2 == 0 else "Noche_1930"

def obtener_guion(c, v):
    ds_host = "api.deep" + "seek.com"
    client = OpenAI(api_key=ds_token, base_url="https://" + ds_host)
    prompt = f"""Eres director de cine biblico para YouTube Shorts. Cita textualmente Libro de Job {c}:{v} (Reina-Valera 1960) en las primeras escenas y continua con una reflexion cristiana profunda de 45 segundos en total (6 escenas).
Devuelve SOLO un JSON valido sin markdown:
{{"titulo": "Job {c}:{v} | Cine Biblico #Shorts", "escenas": [{{"texto": "Frase en espanol", "visual": "Biblical patriarch Job in ancient Middle Eastern robes in dramatic desert storm, cinematic movie frame, golden god rays, hyperrealistic, 8k"}}]}}"""
    r = client.chat.completions.create(model="deepseek-chat", messages=[{"role": "user", "content": prompt}], temperature=0.4)
    raw = re.sub(r"```json|```", "", r.choices[0].message.content).strip()
    return json.loads(raw)

async def crear_voz(txt, path):
    await edge_tts.Communicate(txt, "es-MX-JorgeNeural", rate="-7%").save(path)

def crear_imagen_personaje(prompt_vis, path, seed):
    poll_host = "image.polli" + "nations.ai"
    p_cod = urllib.parse.quote(prompt_vis + ", vertical 9:16, cinematic biblical movie still, dramatic lighting, photorealistic, no text")
    for modelo in ["flux", "turbo"]:
        try:
            url = f"https://{poll_host}/prompt/{p_cod}?width=720&height=1280&seed={seed}&nologo=true&model={modelo}"
            r = requests.get(url, timeout=60)
            if r.status_code == 200 and len(r.content) > 5000 and "image" in r.headers.get("Content-Type", ""):
                with open(path, "wb") as f:
                    f.write(r.content)
                Image.open(path).verify()
                return
        except Exception:
            pass
    Image.new("RGB", (720, 1280), (20, 25, 40)).save(path)

def crear_subtitulo(txt, ancho=720, alto=1280):
    img = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = ImageFont.truetype(fp, 42) if os.path.exists(fp) else ImageFont.load_default()
    lineas = textwrap.wrap(txt, width=25)
    lh = 54
    y0 = int(alto * 0.68)
    draw.rounded_rectangle([(35, y0 - 20), (ancho - 35, y0 + len(lineas) * lh + 20)], radius=20, fill=(0, 0, 0, 155))
    for i, l in enumerate(lineas):
        bb = draw.textbbox((0, 0), l, font=font)
        x = (ancho - (bb[2] - bb[0])) // 2
        y = y0 + i * lh
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2)]:
            draw.text((x + dx, y + dy), l, font=font, fill=(0, 0, 0, 255))
        draw.text((x, y), l, font=font, fill=(255, 255, 255, 255))
    return np.array(img)

data = obtener_guion(cap, vers)
clips = []
for i, esc in enumerate(data["escenas"]):
    mp3_p, png_p = f"a_{i}.mp3", f"f_{i}.png"
    asyncio.run(crear_voz(esc["texto"], mp3_p))
    crear_imagen_personaje(esc["visual"], png_p, 500 + idx * 10 + i)
    aud = AudioFileClip(mp3_p)
    dur = aud.duration + 0.30
    im = Image.open(png_p).convert("RGB").resize((806, 1433), Image.Resampling.LANCZOS)
    base = ImageClip(np.array(im))
    mov = CompositeVideoClip([base.set_position(lambda t, d=dur: (-int(43 * (t / max(d, 0.1))), -int(76 * (t / max(d, 0.1)))))], size=(720, 1280)).set_duration(dur)
    sub = ImageClip(crear_subtitulo(esc["texto"])).set_duration(dur)
    clips.append(CompositeVideoClip([mov, sub]).set_audio(aud))

final = concatenate_videoclips(clips, method="compose")
nombre_base = f"salida_videos/Dia{dia:02d}_{turno}_Job_{cap}_{vers.replace('-', '_')}"
final.write_videofile(nombre_base + ".mp4", fps=24, codec="libx264", audio_codec="aac", verbose=False, logger=None)

with open(nombre_base + "_TITULO.txt", "w", encoding="utf-8") as f:
    f.write(data.get("titulo", f"Job {cap}:{vers} #Shorts") + "\n\n#Biblia #Job #Cristo #Fe #Shorts")

with open(estado_file, "w", encoding="utf-8") as f:
    json.dump({"indice": idx + 1, "ultimo": f"Job {cap}:{vers}", "fecha": str(datetime.datetime.now())}, f, indent=2)
