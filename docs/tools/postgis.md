# PostGIS

PostGIS is the shared spatial database backend used when exposure and scenario data need to be
served to multiple users or visualized by a web application.

## Role

- store building geometry, exposure attributes and scenario results;
- support spatial filtering and joins;
- provide data to Web Explorer;
- retain identifiers that connect displayed buildings to calculator results.

Loss Calculator itself can run from CSV or SpatiaLite without PostGIS. PostGIS is therefore an
integration and publishing layer, not a required input to the command-line calculation.

## Start the bundled database

The `web/` project includes PostgreSQL with PostGIS in Compose. From the repository root:

```bash
make web-up
```

This builds and starts both `postgres` and the web viewer, then waits for their health checks.
PostGIS is published on `localhost:55432` by default. Inspect the containers with:

```bash
make web-status
make web-logs
```

The viewer is read-only and does not initialize schemas. Prepare and populate the Compose database
separately:

```bash
make web-bootstrap
```

Bootstrap activates PostGIS and viewer functions, creates the risk/import schemas, imports the
Andorra exposure database, and imports its Mw 6, 7 and 8 risk scenarios. The Andorra Exposure
Share SQLite file must be present in the fixture location described by `web/README.md`, or
`OXM_IMPORT_DIR` must point to its directory.

Stop containers while retaining the database volume:

```bash
make web-down
```

To deliberately delete the database volume, run `make -C web nuke`. This is destructive and is
not wrapped by the root Makefile.

Generate local configuration from the examples with `make -C web config`. Database targets live
in `web/oxm-web.toml`; Compose-only port overrides can be placed in `web/.env`.
