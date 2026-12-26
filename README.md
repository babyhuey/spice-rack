# Spice Rack

Spice Rack is a small web app for keeping track of the spices in your kitchen. Each spice has a level (Full, Half, Low or Out) and a container size (Small, Medium or Large). As you type a name, the app suggests matches from a built-in catalog of 330 common spices. A shopping list fills itself when something is marked Out.

<img src="docs/screenshot.png" alt="The spice list on a phone, with Full, Half, Low and Out buttons for each spice" width="320">

## How it works

The app is written with FastAPI. Pages are rendered on the server with Jinja2 and updated in place with HTMX. All data lives in a single SQLite file. Access is protected by one username and password using HTTP Basic authentication.

The login is HTTP Basic over plain HTTP, so the password is not encrypted in transit. Run it on a home network or a private network such as Tailscale. If you expose it any further, put it behind a reverse proxy that provides HTTPS.

## First start

You need Docker with the Compose plugin.

```
git clone https://github.com/babyhuey/spice-rack.git
cd spice-rack
cp .env.example .env
```

Edit `.env` and set `SPICE_USER` and `SPICE_PASSWORD`. The app refuses to start if either is empty, and both must be ASCII characters only. Then start it:

```
docker compose up -d --build
```

Open `http://<host>:9926` and log in. To use a different port, change `SPICE_PORT` in `.env`.

## Changing the password

Edit `SPICE_USER` or `SPICE_PASSWORD` in `.env`, then run:

```
docker compose up -d
```

## Backup

All data is in `data/spices.db`, in the `data` folder next to `docker-compose.yml`. Copy that file to back it up, and put it back in the same place to restore.

## Updating

```
git pull
docker compose up -d --build
```

## Deploying on a NAS (QNAP, Synology, Portainer)

Create a stack from this repository in Container Station (QNAP), Container Manager (Synology) or Portainer, using `docker-compose.yml`. Set `SPICE_USER` and `SPICE_PASSWORD` as stack environment variables, or provide a `.env` file next to the compose file. The `./data` folder must be somewhere that persists across restarts.

The compose file uses `network_mode: bridge` because some NAS Docker setups cannot create new compose networks, and a stack that tries to create one fails to start. The container runs as root so that it can create the database file in a bind-mounted `data` folder, which NAS systems often create as root-owned.

## Running the tests

```
docker run --rm -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD":/src -w /src python:3.14-slim sh -c "pip install -q --root-user-action=ignore -r requirements-dev.txt && pytest -q -p no:cacheprovider"
```

## Roadmap

- Mealie integration
- Add a spice from a photo
- A location for each spice

## License

MIT. See `LICENSE`.
