# Generated reference tables

`generate.py` fills the tables of the pages in `src/content/docs/reference/` from the source code of Proxer: the
commands of the CLI, the routes of the API with the scope each one needs, the fields of the workspace files and
settings, the options of the actions, the connection types and the notification events.

A generated table stands between two comments. Text outside of them is written by hand and never touched.

```mdx
{/* generated: fields:VM */}
…
{/* end generated */}
```

## Run it

It imports Proxer, so it needs a checkout with its Python environment:

```bash
git clone https://github.com/Bernotese/proxer.git ../proxer
python3 -m venv ../proxer/backend/.venv
../proxer/backend/.venv/bin/pip install -e ../proxer/backend

../proxer/backend/.venv/bin/python scripts/reference/generate.py --source ../proxer          # write the tables
../proxer/backend/.venv/bin/python scripts/reference/generate.py --source ../proxer --check  # only say what is out of date
```

It starts no service and reads no installation: the workspace it needs is made in a temporary folder.

## Where the words come from

Names, types, limits, defaults and scopes come from the code. The sentences are here:

| File | Holds |
|---|---|
| `routes.yaml` | The routes by area, one line each |
| `fields.yaml` | The fields of each Pydantic model |
| `cli.yaml` | The arguments of each command |
| `events.yaml` | When an event is sent, and its `data` |
| `providers.yaml` | Oldest version and login of each connection type |

The script ends with an error when Proxer has something these files do not name, or the other way round. So after a
release of Proxer: run it, add the missing lines, run it again.

Names of a block: `fields:<Model>`, `options:<Model>`, `settings:<group>` (the groups are at the top of the script),
`api:<area>`, `cli:<command, with dots>`, `events`, `providers`, `actions`.
