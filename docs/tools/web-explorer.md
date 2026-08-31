# Web Explorer

Web Explorer is the map-based review layer for building exposure and imported risk scenarios. Its
intended backend is PostGIS.

## Role

- inspect exposure spatially before calculation;
- display scenario losses and taxonomy mappings;
- filter buildings by occupancy or other attributes;
- support review and disaster-risk-management exploration.

## Docker quick start

From the repository root:

```bash
make web-up
make web-bootstrap
```

Open [http://localhost:18000/](http://localhost:18000/). `web-up` starts PostGIS and the viewer;
`web-bootstrap` explicitly prepares and populates the database. Keeping these separate ensures
the read-only viewer never mutates a database on startup.

```bash
make web-status       # container state and health
make web-logs         # follow the last 100 log lines
make web-down         # stop containers, retain PostGIS data
```

## Run the viewer on the host

Start only Compose PostGIS, prepare it, and run Flask from `web/.venv`:

```bash
make -C web db
make -C web bootstrap TARGET=compose
make web-serve
```

Open [http://localhost:9000/](http://localhost:9000/). The database-free scenario catalog is at
`/catalog.html`.

For an existing local or remote database, configure a named target in `web/oxm-web.toml`:

```bash
make -C web activate TARGET=local
make -C web web TARGET=local
```

Replace `local` with the configured target. `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`,
`DB_PASSWORD`, and `OXM_DB_TARGET` override TOML settings. Set `PGSSLMODE=require` where needed.

The complete import and configuration reference is in `web/README.md`. Published notebook maps
remain the self-contained review option when PostGIS is not running.
