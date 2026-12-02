# Spotify Transfer

[English](#english) · [Italiano](#italiano)

## English

Copy a Spotify library (playlists, liked songs, saved albums, followed artists, followed playlists) from one account to another, or wipe an account after saving a backup.

Pure Python 3 standard library: nothing to install.

### How it works

- **OAuth 2.0 with PKCE**: no client secret stored; a local server on `127.0.0.1:8888` catches the login redirect.
- **Spotify Web API (post–February 2026)**: uses the new `/playlists/{id}/items` and `/me/library` endpoints.
- **Rate limits**: retries on HTTP 429 and 5xx, honoring `Retry-After`.
- **Safe reset**: requires typing a confirmation word and always writes a full backup before deleting anything.
- **Tests**: offline unit tests with a mocked API.

### Setup (once)

1. Create an app at <https://developer.spotify.com/dashboard> (Web API).
2. Redirect URI: `http://127.0.0.1:8888/callback`
3. Under **User Management**, add the accounts you will use (max 5 in development mode).
4. On first run the script asks for the **Client ID** and saves it to `client_id.txt` (git-ignored).

### Usage

Double-click `Spotify Transfer.command` (macOS) or run `python3 spotify_transfer.py`:

1. **Export** the old account's library to `libreria_<account>_<date>.json`
2. **Import** any library or backup in the folder into the new account
3. **Reset** an account (saves `backup_<account>_<date>.json` first, restorable with option 2)

Command line: `python3 spotify_transfer.py export|import <file.json>` or `reset`.

### Limitations

- Playlists owned by other users can't be copied (Spotify doesn't expose their tracks): they are followed instead.
- Local files inside playlists are skipped.
- Each import creates new playlists: importing twice duplicates them.
- The interface text is in Italian.

### Tests

```bash
python3 -m unittest test_spotify_transfer
```

## Italiano

Copia la libreria Spotify (playlist, brani salvati, album salvati, artisti seguiti, playlist seguite) da un account a un altro, oppure svuota un account salvando prima un backup.

Solo Python 3, nessuna libreria da installare.

### Preparazione (una volta sola)

1. Crea un'app su <https://developer.spotify.com/dashboard> (Web API).
2. Redirect URI: `http://127.0.0.1:8888/callback`
3. In **User Management** aggiungi gli account che userai (max 5 in modalità sviluppo).
4. Al primo avvio lo script chiede il **Client ID** e lo salva in `client_id.txt`.

### Uso

Doppio clic su `Spotify Transfer.command` (macOS), oppure `python3 spotify_transfer.py`:

1. **Esporta** la libreria dell'account vecchio in `libreria_<account>_<data>.json`
2. **Importa** una delle librerie/backup della cartella nell'account nuovo
3. **Resetta** un account (salva prima `backup_<account>_<data>.json`, ripristinabile con la scelta 2)

Da riga di comando: `python3 spotify_transfer.py export|import <file.json>` oppure `reset`.

### Limiti

- Le playlist di altri utenti non si possono copiare (Spotify non ne espone i brani): vengono solo seguite.
- I file locali nelle playlist non vengono copiati.
- Ogni import crea playlist nuove: importare due volte le duplica.

### Test

```bash
python3 -m unittest test_spotify_transfer
```
