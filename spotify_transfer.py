#!/usr/bin/env python3
"""Copia la libreria Spotify da un account a un altro.

  Doppio clic su "Spotify Transfer.command" (oppure: python3 spotify_transfer.py)
  python3 spotify_transfer.py export libreria.json   # login con l'account SORGENTE
  python3 spotify_transfer.py import libreria.json   # login con l'account DESTINAZIONE
  python3 spotify_transfer.py reset                  # svuota l'account (salva prima un backup)

Serve un'app su https://developer.spotify.com/dashboard con Redirect URI
http://127.0.0.1:8888/callback; il Client ID viene chiesto una volta e salvato in client_id.txt.
Solo librerie standard: nessuna installazione richiesta.
"""
import base64, hashlib, http.server, json, os, re, secrets, ssl, sys, time, urllib.error, urllib.parse, urllib.request, webbrowser

API = "https://api.spotify.com/v1"
REDIRECT = "http://127.0.0.1:8888/callback"
SCOPES = ("playlist-read-private playlist-read-collaborative user-library-read "
          "playlist-modify-private playlist-modify-public user-library-modify user-follow-modify user-follow-read")
TOKEN = None

# Il Python di python.org su Mac non trova i certificati di sistema: usa quelli di macOS (verifica sempre attiva)
if os.path.exists("/etc/ssl/cert.pem"):
    urllib.request.install_opener(urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile="/etc/ssl/cert.pem"))))


def login(client_id):
    """OAuth PKCE: apre il browser e cattura il codice sul redirect locale."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT, "scope": SCOPES,
        "code_challenge_method": "S256", "code_challenge": challenge, "state": state,
        "show_dialog": "true",  # mostra "Non sei tu?" per poter cambiare account
    })
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("Fatto, puoi chiudere questa scheda.".encode())

        def log_message(self, *a):
            pass

    # la porta va aperta PRIMA del browser, altrimenti Spotify reindirizza nel vuoto
    try:
        srv = http.server.HTTPServer(("127.0.0.1", 8888), Handler)
    except OSError:
        sys.exit("La porta 8888 è occupata da un altro programma (spesso una finestra precedente di "
                 "questo script ancora aperta, oppure Jupyter). Chiudilo e riprova.\n"
                 "Per vedere chi la usa: lsof -nP -iTCP:8888 -sTCP:LISTEN")
    print("Se il browser non si apre, visita:\n" + url)
    webbrowser.open(url)
    with srv:
        while "code" not in got and "error" not in got:
            srv.handle_request()
    if got.get("state") != state or "code" not in got:
        sys.exit(f"Login fallito: {got.get('error', 'state non valido')}")
    body = urllib.parse.urlencode({
        "grant_type": "authorization_code", "code": got["code"], "redirect_uri": REDIRECT,
        "client_id": client_id, "code_verifier": verifier,
    }).encode()
    with urllib.request.urlopen("https://accounts.spotify.com/api/token", body) as r:
        return json.load(r)["access_token"]


def api(method, path, params=None, body=None):
    url = (path if path.startswith("http") else API + path)
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data, method=method, headers={
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    for _ in range(5):
        try:
            with urllib.request.urlopen(req) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(int(e.headers.get("Retry-After", 2)) + 1)
                continue
            sys.exit(f"Errore {e.code} su {method} {path}: {e.read().decode()[:300]}")
    sys.exit(f"Troppi tentativi falliti su {method} {path}")


def paged(path, params=None, key=None):
    # key: /me/following incapsula la pagina in {"artists": {...}}
    page = api("GET", path, {"limit": 50, **(params or {})})
    while page:
        page = page[key] if key else page
        yield from page["items"]
        page = api("GET", page["next"]) if page.get("next") else None


def uri_of(entry):
    # Feb 2026: il campo "track" è diventato "item"; i file locali non si possono copiare
    t = entry.get("item") or entry.get("track")
    return t["uri"] if t and t.get("uri") and not entry.get("is_local") else None


def export_library():
    me = api("GET", "/me")["id"]
    lib = {"liked": [], "albums": [], "artists": [], "playlists": [], "followed": []}
    for p in paged("/me/playlists"):
        if p["owner"]["id"] == me or p.get("collaborative"):
            uris = [u for u in map(uri_of, paged(f"/playlists/{p['id']}/items")) if u]
            lib["playlists"].append({"name": p["name"], "uri": p["uri"], "description": p.get("description") or "",
                                     "public": bool(p.get("public")), "uris": uris})
            print(f"  playlist '{p['name']}': {len(uris)} brani")
        else:
            # Spotify non permette di leggere i brani delle playlist altrui: le seguiamo e basta
            lib["followed"].append({"name": p["name"], "uri": p["uri"]})
    lib["liked"] = [u for u in map(uri_of, paged("/me/tracks")) if u]
    lib["albums"] = [a["album"]["uri"] for a in paged("/me/albums")]
    lib["artists"] = [a["uri"] for a in paged("/me/following", {"type": "artist"}, "artists")]
    print(f"  brani salvati: {len(lib['liked'])}, album: {len(lib['albums'])}, "
          f"artisti: {len(lib['artists'])}, playlist seguite: {len(lib['followed'])}")
    return lib


def chunks(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def import_library(lib):
    for p in lib["playlists"]:
        new = api("POST", "/me/playlists", body={
            "name": p["name"], "description": p["description"], "public": p["public"]})
        for c in chunks(p["uris"], 100):
            api("POST", f"/playlists/{new['id']}/items", body={"uris": c})
        print(f"  creata '{p['name']}' ({len(p['uris'])} brani)")
    # /me/library accetta max 40 URI; ordine invertito così i più recenti restano in cima
    # .get: i file esportati con la versione precedente non hanno album/artisti
    to_save = ([f["uri"] for f in lib["followed"]] + lib.get("artists", [])
               + lib.get("albums", [])[::-1] + lib["liked"][::-1])
    for c in chunks(to_save, 40):
        api("PUT", "/me/library", {"uris": ",".join(c)})
    print(f"  salvati {len(lib['liked'])} brani e {len(lib.get('albums', []))} album, seguiti "
          f"{len(lib.get('artists', []))} artisti e {len(lib['followed'])} playlist")


def reset_library(lib):
    """Svuota l'account: per Spotify cancellare una propria playlist significa smettere di seguirla."""
    to_remove = ([p["uri"] for p in lib["playlists"]] + [f["uri"] for f in lib["followed"]]
                 + lib["artists"] + lib["albums"] + lib["liked"])
    for c in chunks(to_remove, 40):
        api("DELETE", "/me/library", {"uris": ",".join(c)})
    print(f"  rimossi {len(lib['playlists']) + len(lib['followed'])} playlist, {len(lib['liked'])} brani, "
          f"{len(lib['albums'])} album e {len(lib['artists'])} artisti")


HERE = os.path.dirname(os.path.abspath(__file__))
ID_FILE = os.path.join(HERE, "client_id.txt")


def get_client_id():
    """Chiede il Client ID solo la prima volta e lo ricorda in client_id.txt."""
    saved = open(ID_FILE).read() if os.path.exists(ID_FILE) else ""
    client_id = (os.environ.get("SPOTIFY_CLIENT_ID") or saved or input(
        "Incolla il Client ID della tua app (developer.spotify.com > la tua app > Settings): "))
    client_id = client_id.strip().strip("'\"<>")
    if not re.fullmatch(r"[0-9a-f]{32}", client_id):
        if saved:
            os.remove(ID_FILE)  # così al prossimo avvio lo richiede
        sys.exit(f"Client ID non valido: {client_id!r}\nDeve essere di 32 caratteri (numeri e lettere a-f): "
                 "copialo dalla pagina Settings della tua app nella dashboard (non il Client secret).")
    with open(ID_FILE, "w") as f:
        f.write(client_id)
    return client_id


def save_lib(lib, prefix, me):
    """Ogni export/backup va in un file nuovo: account e data nel nome, niente sovrascritture."""
    name = re.sub(r"[^\w-]+", "_", me.get("display_name") or me["id"]).strip("_") or me["id"]
    path = os.path.join(HERE, f"{prefix}_{name}_{time.strftime('%Y%m%d-%H%M%S')}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(lib, f, ensure_ascii=False, indent=2)
    return path


def choose_library():
    """Elenca librerie e backup nella cartella (più recenti prima) e fa scegliere quale importare."""
    files = sorted((f for f in os.listdir(HERE) if f.endswith(".json")
                    and (f.startswith(("libreria", "backup_")))),
                   key=lambda f: os.path.getmtime(os.path.join(HERE, f)), reverse=True)
    if not files:
        sys.exit("Nessuna libreria nella cartella: fai prima l'esportazione (scelta 1).")
    print("\nLibrerie disponibili:")
    for i, f in enumerate(files, 1):
        try:
            with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                lib = json.load(fh)
            info = f"{len(lib['playlists'])} playlist, {len(lib['liked'])} brani"
        except (ValueError, KeyError, TypeError):
            info = "file non valido"
        print(f"  {i}) {f}  ({info})")
    scelta = input(f"Quale vuoi importare? (1-{len(files)}): ").strip()
    if not scelta.isdigit() or not 1 <= int(scelta) <= len(files):
        sys.exit("Scelta non valida.")
    return os.path.join(HERE, files[int(scelta) - 1])


def main():
    global TOKEN
    if len(sys.argv) == 3 and sys.argv[1] in ("export", "import"):
        cmd, path = sys.argv[1], sys.argv[2]
    elif sys.argv[1:] == ["reset"]:
        cmd, path = "reset", None
    elif len(sys.argv) == 1:
        scelta = input("\n1) Esporta la libreria dall'account VECCHIO\n"
                       "2) Importa una libreria nell'account NUOVO\n"
                       "3) Resetta (svuota) la libreria di un account\nScegli 1, 2 o 3: ").strip()
        if scelta not in ("1", "2", "3"):
            sys.exit("Scelta non valida.")
        cmd = {"1": "export", "2": "import", "3": "reset"}[scelta]
        path = choose_library() if cmd == "import" else None
    else:
        sys.exit(__doc__)
    if cmd == "import" and not os.path.exists(path):
        sys.exit(f"Non trovo {path}.")
    client_id = get_client_id()
    who = {"export": "VECCHIO", "import": "NUOVO", "reset": "da SVUOTARE"}[cmd]
    print(f"\nNel browser accedi con l'account {who} "
          "(se compare quello sbagliato clicca \"Non sei tu?\").")
    TOKEN = login(client_id)
    if cmd == "reset":
        me = api("GET", "/me")
        print(f"\nATTENZIONE: verranno rimossi TUTTI i brani salvati, album, artisti seguiti e playlist "
              f"dell'account \"{me.get('display_name') or me['id']}\" ({me['id']}).")
        if input("Per confermare scrivi CANCELLA: ").strip() != "CANCELLA":
            sys.exit("Annullato, non è stato toccato nulla.")
        lib = export_library()
        backup = save_lib(lib, "backup", me)
        print(f"Backup salvato in {backup}")
        reset_library(lib)
        print("Reset completato. Per ripristinare: scelta 2 e seleziona il backup qui sopra.")
    elif cmd == "export":
        lib = export_library()
        if path:  # da riga di comando si sceglie il file
            with open(path, "w", encoding="utf-8") as f:
                json.dump(lib, f, ensure_ascii=False, indent=2)
        else:
            path = save_lib(lib, "libreria", api("GET", "/me"))
        print(f"Esportato in {path}\nOra rilancia e scegli 2 per importare nell'account nuovo.")
    else:
        with open(path, encoding="utf-8") as f:
            import_library(json.load(f))
        print("Importazione completata.")


if __name__ == "__main__":
    main()
