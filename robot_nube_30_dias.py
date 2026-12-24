def crear_imagen_personaje(prompt_vis, path, seed):
    poll_host = "image.polli" + "nations.ai"
    p_cod = urllib.parse.quote(prompt_vis + ", vertical 9:16, cinematic biblical movie still, dramatic lighting, photorealistic, no text")
    for modelo in ["flux", "turbo"]:
        try:
            url = f"https://{poll_host}/prompt/{p_cod}?width=720&height=1280&seed={seed}&nologo=true&model={modelo}"
            r = requests.get(url, timeout=45, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200 and len(r.content) > 5000 and "image" in r.headers.get("Content-Type", ""):
                with open(path, "wb") as f:
                    f.write(r.content)
                Image.open(path).verify()
                return
        except Exception:
            pass

    pb_host = "pixa" + "bay.com"
    pb_key = "59366283-b8c5d309ccd65651368eb5db9"
    try:
        res = requests.get(f"https://{pb_host}/api/?key={pb_key}&q=desert+sunset+storm+clouds&image_type=photo&orientation=vertical&per_page=15", timeout=15).json()
        hits = res.get("hits", [])
        if hits:
            img_url = hits[seed % len(hits)]["largeImageURL"]
            img_data = requests.get(img_url, timeout=20).content
            with open(path, "wb") as f:
                f.write(img_data)
            return
    except Exception:
        pass

    Image.new("RGB", (720, 1280), (20, 25, 40)).save(path)
