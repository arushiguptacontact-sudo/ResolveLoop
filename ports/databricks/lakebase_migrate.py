"""Databricks port, step 3: move the operational database to Lakebase (managed Postgres).

    uv run --extra databricks python ports/databricks/lakebase_migrate.py
    # then run the agent and the evals on Lakebase:
    set -a; . ./.env.lakebase; set +a
    uv run --extra databricks python ports/databricks/mlflow_eval.py \
        --name databricks-scenarios-lakebase

Lakebase is Postgres, so nothing in the agent changes: the same schema, pgvector index,
read-only role and row-level security policies are applied by the same code as locally
(`resolveloop.db.provision`). This script finds or creates the Lakebase project (Free Edition
allows one), connects with a short-lived OAuth credential for your Databricks identity, and
provisions it with the 40 synthetic scenarios and the policy pack (no CFPB text).

Native Postgres logins are enabled on the project so the agent's two roles keep password
authentication, as in the neutral build. In production they would be Databricks service
principals with OAuth tokens instead. The connection strings go to .env.lakebase (gitignored).
"""

from __future__ import annotations

import os
import sys
from urllib.parse import quote

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

from databricks.sdk import WorkspaceClient  # noqa: E402
from databricks.sdk.errors import NotFound  # noqa: E402
from databricks.sdk.service import postgres as pg  # noqa: E402

from resolveloop.config import REPO_ROOT  # noqa: E402
from resolveloop.db.provision import provision  # noqa: E402

PROJECT_ID = os.getenv("LAKEBASE_PROJECT", "resolveloop")


def project(w: WorkspaceClient) -> pg.Project:
    name = f"projects/{PROJECT_ID}"
    try:
        p = w.postgres.get_project(name)
    except NotFound:
        print(f"creating Lakebase project {PROJECT_ID} (a few minutes)...")
        p = w.postgres.create_project(
            pg.Project(spec=pg.ProjectSpec(display_name="ResolveLoop", pg_version=17,
                                           enable_pg_native_login=True)),
            project_id=PROJECT_ID).wait()
    if not (p.status and p.status.enable_pg_native_login):
        p = w.postgres.update_project(
            name, pg.Project(spec=pg.ProjectSpec(enable_pg_native_login=True)),
            pg.FieldMask(field_mask=["spec.enable_pg_native_login"])).wait()
    return p


def read_write_endpoint(w: WorkspaceClient, p: pg.Project) -> pg.Endpoint:
    branches = list(w.postgres.list_branches(parent=p.name))
    branch = next((b for b in branches if b.status and b.status.default), branches[0])
    for ep in w.postgres.list_endpoints(parent=branch.name):
        if (ep.status and ep.status.endpoint_type == pg.EndpointType.ENDPOINT_TYPE_READ_WRITE
                and ep.status.hosts and ep.status.hosts.host):
            return ep
    sys.exit(f"no read-write endpoint on {branch.name}")


def main() -> None:
    if not (os.getenv("DATABRICKS_HOST") and os.getenv("DATABRICKS_TOKEN")):
        sys.exit("set DATABRICKS_HOST and DATABRICKS_TOKEN in .env")
    w = WorkspaceClient()
    p = project(w)
    ep = read_write_endpoint(w, p)
    token = w.postgres.generate_database_credential(endpoint=ep.name).token
    user = w.current_user.me().user_name
    admin_url = (f"postgresql://{quote(user, safe='')}:{quote(token, safe='')}@"
                 f"{ep.status.hosts.host}/databricks_postgres?sslmode=require")
    print(f"Lakebase project {PROJECT_ID}, endpoint {ep.name}, Postgres {p.status.pg_version}")
    provision(admin_url, REPO_ROOT / ".env.lakebase")


if __name__ == "__main__":
    main()
