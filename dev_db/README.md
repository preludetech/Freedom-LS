# Development Database

If you are running the Django development server or the unit tests then you will need to run a database.

## prerequisites for running this database

1. Install Docker
2. Install Docker-compose

## How about I just install it on my operating system?

You can do that if you really want to BUT then you are on your own when you break it.

Docker is nice because absolutely everything you need to run a properly configured database is in this directory. And if you break it or want a clean system then resetting the db is trivial.

## Commands

To run the db:

```
docker compose up
```

To reset your development databases so that they are fresh and clean:

```
./cleanup_devdb.sh
docker-compose up
```

## Interacting with the databases via django

Once your composition is up and running:

```
python manage.py [any command that interacts with the database]
```

This just works.

## Database names

The server is shared by every project and worktree on the machine, so each database name carries
the project's prefix and the branch: `db_<prefix>_<branch>`, with `test_db_<prefix>_<branch>` for
the tests. FreedomLS's prefix is `fls`, set as `DB_PREFIX` in `config/settings_dev.py`, so `main`
uses `db_fls_main`. A concrete project sets its own prefix.

To list this repository's databases whose worktree is gone, add `--drop` to remove them:

```
uv run python -m dev_db.stale_dbs
```

## Email (Mailpit)

The composition also runs a Mailpit service. Once the composition is up, the Mailpit web inbox is available at `http://localhost:8025`. See the root `README.md` for full details on dev email setup.
