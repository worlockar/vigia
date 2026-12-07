#!/usr/bin/env python3
# vigia.py — vigía EXTERNO de los sitios de Worlock (04/12/2026, decisión de Worlock: opción A, repo público en GitHub Actions
# cada 5 min). Corre fuera de toda la infra propia: si el VPS se cae entero, esto igual avisa. Solo direcciones públicas;
# el webhook de Discord y el tema de ntfy son secretos del repo (nunca en el código).
# Avisa una vez cuando algo se cae (2 fallas seguidas, para no avisar por un pestañeo) y una vez cuando vuelve.
# Estado entre corridas: estado.json (lo guarda/restaura actions/cache).
import json, os, socket, sys, time, urllib.request

SITIOS = [  # (nombre, url o host:puerto, códigos que cuentan como «anda»)
    ("dota2.ar", "https://dota2.ar/", {200}),
    ("worlock.ar", "https://www.worlock.ar/", {200}),
    ("La Caldera", "https://caldera.worlock.ar/health", {200}),
    ("login y API de worlock", "https://api.worlock.ar/auth/v1/health", {200}),
    ("gastos", "https://gastos.worlock.ar/", {200}),
    ("La Cabina", "https://lacabina.worlock.ar/", {200, 401}),   # 401 = portón de prelanzamiento
    ("respaldo de D2AR", "https://respaldo.dota2.ar/", {200}),
    ("Minecraft", "tcp://dota2.ar:25565", None),
    # 07/12/2026 (checklist A11.4): la página del VPS dice VIGIA_OK solo si bots, webs, Minecraft, disco y los vigilantes de adentro
    # (guardián, secretario, alertas directas, vigía del disco, centinela, integridad) están corriendo. Si alguno se para, avisa este.
    ("vigilantes del VPS", "https://api.worlock.ar/vigia", {200}, "VIGIA_OK"),
]
EST = "estado.json"

def probar(url, ok, texto=None):
    t0 = time.time()
    try:
        if url.startswith("tcp://"):
            h, p = url[6:].rsplit(":", 1)
            socket.create_connection((h, int(p)), timeout=10).close(); return True, "abierto", time.time() - t0
        r = urllib.request.Request(url, headers={"User-Agent": "vigia-externo (github actions)"})
        try:
            resp = urllib.request.urlopen(r, timeout=15); c = resp.status
            cuerpo = resp.read(2000).decode("utf-8", "replace") if texto else ""
        except urllib.error.HTTPError as e: c, cuerpo = e.code, ""
        if texto and c in ok and texto not in cuerpo:
            return False, cuerpo.split(": ", 1)[-1].strip()[:200] or "sin " + texto, time.time() - t0
        return c in ok, str(c), time.time() - t0
    except Exception as e:
        return False, type(e).__name__, time.time() - t0

def avisar(texto):
    hook, ntfy = os.environ.get("DISCORD_WEBHOOK"), os.environ.get("NTFY_TOPIC")
    if "--seco" in sys.argv or not (hook or ntfy): print("[sin avisar]", texto); return
    if hook:
        urllib.request.urlopen(urllib.request.Request(hook, data=json.dumps({"content": texto[:1900]}).encode(),
                               headers={"Content-Type": "application/json", "User-Agent": "vigia-externo"}), timeout=15)
    if ntfy:
        urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/" + ntfy, data=texto.encode(), headers={"Title": "Vigía externo"}), timeout=15)

def vuelta(est):
    caidos_nuevos, volvieron = [], []
    for nombre, url, ok, *tx in SITIOS:
        bien, det, seg = probar(url, ok, *tx)
        if not bien:   # segunda prueba enseguida: descarta un pestañeo de la red de GitHub
            time.sleep(5); bien, det, seg = probar(url, ok, *tx)
        e = est.get(nombre, {"fallas": 0, "caido": False})
        e["fallas"] = 0 if bien else e["fallas"] + 1
        if e["fallas"] >= 2 and not e["caido"]: e["caido"] = True; e["desde"] = time.strftime("%d/%m %H:%M UTC"); caidos_nuevos.append(f"{nombre} ({det})")
        if bien and e["caido"]: volvieron.append(f"{nombre} (caído desde {e.get('desde', '?')})"); e["caido"] = False
        est[nombre] = e
        print(f"{time.strftime('%H:%M')} {'ok ' if bien else 'MAL'} {nombre:24s} {det:12s} {seg:.2f}s", flush=True)
    try:
        if caidos_nuevos: avisar("🔴 **Vigía externo**: no responde " + ", ".join(caidos_nuevos) + ". Visto desde GitHub (fuera del VPS).")
        if volvieron: avisar("✅ **Vigía externo**: volvió " + ", ".join(volvieron) + ".")
    except Exception as ex:
        print("no se pudo avisar:", type(ex).__name__, flush=True)
    json.dump(est, open(EST, "w"))

# 05/12/2026: GitHub demora muchísimo los cron de un repo nuevo (4 corridas en 22 h en vez de cada 5 min). Por eso una corrida
# dura casi 6 h y prueba cada 5 min (--bucle MINUTOS); al terminar el workflow se relanza solo. El cron queda de red de seguridad.
est = json.load(open(EST)) if os.path.exists(EST) else {}
minutos = int(sys.argv[sys.argv.index("--bucle") + 1]) if "--bucle" in sys.argv else 0
fin = time.time() + minutos * 60
while True:
    vuelta(est)
    if time.time() + 300 > fin: break
    time.sleep(300 - (time.time() % 300))   # a la próxima marca de 5 minutos
