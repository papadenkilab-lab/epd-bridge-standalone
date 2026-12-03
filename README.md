# EPD Bridge (standalone)

Google Photos shared album -> e-paper display bridge server, standalone edition.
Runs on a generic Python host (e.g. Pterodactyl panel): the panel starts app.py,
which loads settings from .env in this directory (never commit .env).
Set PUBLIC_PORT to serve the feed and the admin UI through one public port.
Set TLS_CERT / TLS_KEY to serve HTTPS.

Note: NotoSansJP-Regular.ttf (the rendering font) is not in this repo because the
push tool only handles text files. Place it next to bridge.py on the host;
servers updated in place via git pull keep their existing copy.
