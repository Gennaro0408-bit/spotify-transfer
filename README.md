# Spotify Transfer

Copia la libreria Spotify (playlist, brani salvati, album salvati, artisti seguiti, playlist seguite) da un account a un altro, oppure svuota un account salvando prima un backup.

Solo Python 3, nessuna libreria da installare.

## Preparazione (una volta sola)

1. Crea un'app su <https://developer.spotify.com/dashboard> (Web API).
2. Redirect URI: `http://127.0.0.1:8888/callback`
3. In **User Management** aggiungi gli account che userai (max 5 in modalità sviluppo).
4. Al primo avvio lo script chiede il **Client ID** e lo salva in `client_id.txt`.

## Uso

Doppio clic su `Spotify Transfer.command` (macOS), oppure `python3 spotify_transfer.py`:

1. **Esporta** la libreria dell'account vecchio in `libreria_<account>_<data>.json`
2. **Importa** una delle librerie/backup della cartella nell'account nuovo
3. **Resetta** un account (salva prima `backup_<account>_<data>.json`, ripristinabile con la scelta 2)

Da riga di comando: `python3 spotify_transfer.py export|import <file.json>` oppure `reset`.

## Limiti

- Le playlist di altri utenti non si possono copiare (Spotify non ne espone i brani): vengono solo seguite.
- I file locali nelle playlist non vengono copiati.
- Ogni import crea playlist nuove: importare due volte le duplica.

## Test

```bash
python3 -m unittest test_spotify_transfer
```
