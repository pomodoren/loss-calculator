# Tools

The workflow combines several tools with different responsibilities. Some are bundled in this
repository; others are Python dependencies or related services.

| Tool | Role | Where it runs |
| --- | --- | --- |
| PostGIS | shared spatial database backend | external service |
| GDE libraries | exposure and database access primitives | Python dependencies |
| Earthquake Gen | OpenQuake scenario preparation and export | this repository |
| Loss Calculator | damage and loss calculation | this repository |
| Web Explorer | map-based exposure and risk review | related web application |
| Building Exposure Plugin | creation and inspection of building exposure | related plugin |

The city examples connect them in the order needed by the workflow. A tool being available does
not imply that compatible data exist for every city.

## Bring up PostGIS and Web Explorer

```bash
make web-up
make web-bootstrap
```

Open [http://localhost:18000/](http://localhost:18000/). See [PostGIS](postgis.md) for database
setup and [Web Explorer](web-explorer.md) for Docker, host-development and remote-database modes.
