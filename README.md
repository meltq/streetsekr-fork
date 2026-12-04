<p align="center">
    <img src="docs/icon/icon.png" alt="App Icon" width="100" />
    <br>
    v3.0.0
</p>

# StreetSeekr

StreetSeekr is an open-source alternative to [GeoGuessr](https://www.geoguessr.com/), based on [Panoramax](https://panoramax.fr/). It allows players to explore random street-level images from around the world and guess their locations on a map. The game supports multiple rounds and players, making it a fun and engaging experience. My initial motivation was heavily inspired by [Earthwalker](https://gitlab.com/glatteis/earthwalker).

## 💪 Features

- Create and join multiplayer games with friends
- Explore random street-level images from around the world
- Guess locations on an interactive map
- View scores and rankings after each round

## 🖼️ Impressions

<table>
    <tr>
        <td><img src="docs/feature_graphics/homepage.png" width="100%"></td>
        <td><img src="docs/feature_graphics/lobby.png" width="100%"></td>
    </tr>
    <tr>
        <td><img src="docs/feature_graphics/game.png" width="100%"></td>
        <td><img src="docs/feature_graphics/end_round.png" width="100%"></td>
    </tr>
</table>

## 📦 Installation

### Prerequisites

1. Docker and Docker Compose installed on your machine.
2. (Optional) A Panoramax API endpoint and viewer URL — by default the federated central instance (`https://api.panoramax.xyz`) is used, so no instance of your own is required.

### Steps

1. Clone the repository:
   ```bash
   git clone https://github.com/doen1el/street_seekr.git
   ```
2. Navigate to the project directory:
   ```bash
   cd street_seekr
   ```
3. Edit the `docker-compose.yml` file to you're needs:

  3.1: Set your Panoramax API endpoint and viewer URL under the `web` service.

   By default StreetSeekr uses the **federated central instance**, which searches across _all_ public Panoramax instances for real worldwide coverage — so you don't need to change anything:

   ```yaml
   environment:
     - PANORAMAX_API_URL=https://api.panoramax.xyz/api
     - PUBLIC_PANORAMAX_VIEWER_URL=https://api.panoramax.xyz
   ```

   To pin a single instance instead (e.g. France-only), point these at it, for example `https://panoramax.ign.fr/api` / `https://panoramax.ign.fr`.

   To query several instances at once, use the CSV plural variables (matched by position):

   ```yaml
   environment:
     - PANORAMAX_API_URLS=https://api.panoramax.xyz/api,https://panoramax.ign.fr/api
     - PUBLIC_PANORAMAX_VIEWER_URLS=https://api.panoramax.xyz,https://panoramax.ign.fr
   ```

   Optional token for private instances:

   ```yaml
   environment:
     - PANORAMAX_API_TOKEN=your_bearer_token
   ```

  3.2 (Optional) Stats and the leaderboard are stored in an embedded SQLite database (`node:sqlite`) — no separate database service is required. The file lives on the `db_data` volume (`STREETSEEKR_DB=/data/streetseekr.db`). To change the host port, edit the `web` service's `ports`:

   ```yaml
   web:
     ports:
       - 'PORT:3000'
   ```

  3.3 (Optional) If you want to change the default domain, you can modify the `ORIGIN` environment variable under the `web` service.

   ```yaml
   environment:
     - ORIGIN=http://yourdomain.com
   ```

4. Start the application using Docker Compose:
   ```bash
   docker-compose up -d --build
   ```
5. Open your web browser and go to `http://localhost:5173` to access the application.

6. (Optional) If you are using a reverse proxy like [Nginx Proxy Manager](https://nginxproxymanager.com/), enable **WebSocket support** (the realtime game runs over a `/ws` endpoint) and, when serving from a different domain, set `STREETSEEKR_ALLOWED_ORIGINS` on the `web` service. Recommended headers:
   ```nginx
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
    send_timeout 3600s;
    client_max_body_size 10m;
   ```

## 🚀 Contributing

You can of course open issues for bugs, feedback, and feature ideas. All suggestions are very welcome :)

## 📜 Credits

- [Panoramax](https://panoramax.fr/)
- [Earthwalker](https://gitlab.com/glatteis/earthwalker)
- [Leaflet](https://github.com/Leaflet)
- [Nominatim](https://nominatim.openstreetmap.org)
- [Svelte](https://svelte.dev/)
- [DaisyUI](https://daisyui.com/)
- [Lucide](https://lucide.dev/)
- [SQLite](https://www.sqlite.org/)
- [ws](https://github.com/websockets/ws)
- [DiceBear](https://www.dicebear.com/)

## Deploy on Render

Push this version to a Git repository you control. In the Render dashboard,
select **New > Blueprint** and connect that repository. The root
`render.yaml` creates a free Docker web service in Singapore using the
existing Dockerfile. The Node server serves both the site and its game
WebSocket on the same port.

The server already includes the R2 panorama catalog. The browser loads images
from R2 directly when the bucket allows the deployed origin. Add the service's
HTTPS origin to the bucket's CORS allowed origins to keep image traffic off
Render. If the browser cannot fetch a panorama directly, the game can fetch
it through its own server.

Render's free service spins down after 15 minutes with no inbound traffic.
Active rooms are held in memory and SQLite statistics are stored on ephemeral
disk, so both reset when the instance restarts.

## Curated panoramas

Run the local demo from `client/` with Node.js 24 or later:

```sh
npm ci
npm run dev:curated
```

Open http://127.0.0.1:5173 and start a solo game, or create a room and join from a private window. Leave the area unrestricted. The default catalog draws randomly from 3,000 R2-hosted panoramas, including 2,000 across 100 Indian urban areas and 1,000 across 25 other countries. The server keeps the answer coordinates and selects the same panorama for everyone in a room.

To use the three synthetic images from disk instead, run `STREETSEEKR_PANORAMA_CATALOG=demo/synthetic-panoramas.json npm run dev:curated`.

For your own collection, point `STREETSEEKR_PANORAMA_CATALOG` at a JSON file before starting the server. Each row needs a unique ID, answer coordinates in `[longitude, latitude]` order, and one source:

```json
[
  {
    "id": "street-01",
    "location": [-0.1276, 51.5072],
    "localPath": "./images/street-01.jpg"
  },
  {
    "id": "street-02",
    "location": [2.3522, 48.8566],
    "imageUrl": "https://images.example.com/street-02.jpg",
    "attribution": "Photographer and image license"
  }
]
```

Use a 2:1 equirectangular image. Local JPEG, PNG and WebP paths can be absolute or relative to the catalog file. Remote images should allow CORS requests from your game's origin. When deploying in Docker, mount the catalog and any local images at paths inside the container and set the environment variable accordingly.

The host's area restriction filters the catalog. Each match draws without repeats and uses fewer rounds if the eligible pool is smaller than the requested count. Restart the server after editing the catalog. Set `STREETSEEKR_PANORAMA_CATALOG` to an empty value to use the original Panoramax selection.

The game preloads the [Natural Earth populated places](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-populated-places/) dataset as a local app asset for English city labels. Boundaries, streets, and other basemap details use OpenFreeMap tiles.

Set the lobby’s **Rounds** to `0` for unlimited play. The game cycles through the selected panorama pool as needed. Set **Time** to `0` for untimed rounds. The host reveals the answer, then chooses **Next round** or **End game** from the results screen.
