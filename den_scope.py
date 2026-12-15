"""
Workspace isolation (Den 2.2). The browser names the workspace it is showing in the X-Den-Area header on every
request; ScopeMiddleware keeps it for the length of that request, and every list, count, search and report the
Den hands back is cut down to that workspace. Nothing from another workspace leaves the server.

What belongs to a workspace:
- a project: its `category` (den_areas.py). The General project is the one exception - it is a shared container,
  and each thing in it carries its own workspace in an `area` column (set when it is made, see db.add_task).
- a task / chat: its project's workspace; in General, its own `area` (a reply always takes its chat's).
- anything else with an `area` column (notes, checklist, schedules, clients, usage...): its project's workspace when
  it has a real project, else its own `area`.
- anything from before workspaces were strict (no `area` yet): the General project's workspace (Personal).

A request without the header (the worker, Alexa, modules talking to the core, tests) is not scoped, so background
work is never cut short. Paths naming one item (/tasks/12, /projects/3...) answer 404 from another workspace, for
every method, so an item can't be read or changed from the wrong workspace either.
"""

import contextvars
import json
import re
from typing import Any, Iterable, Optional

import db

HEADER = b"x-den-area"
_AREA: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("den_area", default=None)


# ---------------------------------------------------------------- the current workspace

def current() -> Optional[str]:
    """The workspace this request is scoped to, or None (not scoped: every workspace)."""
    return _AREA.get()


def use(area: Optional[str]):
    """Scope the calling code to `area` (tests, and the middleware). Returns a token for reset()."""
    return _AREA.set(area or None)


def reset(token) -> None:
    _AREA.reset(token)


class _Snapshot:
    """The projects, looked up once per call: which are in the workspace, and which one is General."""

    def __init__(self, area: str):
        self.area = area
        self.general_id: Optional[int] = None
        self.default = "personal"
        self.project_area: dict[int, str] = {}
        for p in db.list_projects(include_deleted=True):
            if db.is_general_project(p):
                self.general_id = p["id"]
                self.default = p.get("category") or "personal"
            else:
                self.project_area[p["id"]] = p.get("category") or "personal"
        self.pids = {pid for pid, a in self.project_area.items() if a == area}

    def of(self, project_id: Optional[int], own: Optional[str]) -> str:
        """The workspace of a row with this project and its own `area` value."""
        if project_id is not None and project_id in self.project_area:
            return self.project_area[project_id]
        return own or self.default


def _snap() -> Optional[_Snapshot]:
    a = current()
    return _Snapshot(a) if a else None


def default_area() -> str:
    for p in db.list_projects(include_deleted=True):
        if db.is_general_project(p):
            return p.get("category") or "personal"
    return "personal"


def area_for_new(project_id: Optional[int] = None) -> Optional[str]:
    """What to store in a new row's `area`: the request's workspace (None outside a request)."""
    return current()


# ---------------------------------------------------------------- checks in Python

def project_ok(p: Optional[dict[str, Any]], snap: Optional[_Snapshot] = None) -> bool:
    if not p or not current():
        return True
    if db.is_general_project(p):
        return True
    return (p.get("category") or "personal") == current()


def projects(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [p for p in items if project_ok(p)]


def row_ok(row: Optional[dict[str, Any]], snap: Optional[_Snapshot] = None, project_key: str = "project_id") -> bool:
    """A task, or any row with a project id and maybe an `area` of its own."""
    if row is None:
        return True
    s = snap or _snap()
    if s is None:
        return True
    return s.of(row.get(project_key), row.get("area")) == s.area


def rows(items: Optional[Iterable[dict[str, Any]]], project_key: str = "project_id") -> list[dict[str, Any]]:
    """Keep only the rows in the current workspace (all of them when not scoped)."""
    if items is None:
        return []
    items = list(items)
    s = _snap()
    if s is None:
        return items
    return [r for r in items if isinstance(r, dict) and s.of(r.get(project_key), r.get("area")) == s.area]


def task_ok(task_id: Optional[int]) -> bool:
    if task_id is None or not current():
        return True
    t = db.get_task(int(task_id))
    return t is None or row_ok(t)


def task_ids() -> Optional[set[int]]:
    """Ids of every task in the workspace, or None when not scoped."""
    sql, args = task_sql("t")
    if not args and sql == "1=1":
        return None
    with db._lock:
        return {r[0] for r in db.get_conn().execute(f"SELECT t.id FROM tasks t WHERE {sql}", args).fetchall()}


def by_task(items: Optional[Iterable[dict[str, Any]]], key: str = "task_id") -> list[dict[str, Any]]:
    """Keep rows whose task is in the workspace (approvals, task events...). Rows without a task are dropped."""
    items = list(items or [])
    ids = task_ids()
    if ids is None:
        return items
    return [r for r in items if isinstance(r, dict) and r.get(key) in ids]


def client_ids() -> Optional[set[int]]:
    """Clients in the workspace: one of their projects is in it, or they were added in it. None when not scoped."""
    s = _snap()
    if s is None:
        return None
    with db._lock:
        conn = db.get_conn()
        out: set[int] = set()
        for r in conn.execute("SELECT id, client_id FROM projects WHERE client_id IS NOT NULL").fetchall():
            if r[0] in s.pids:
                out.add(r[1])
        with_projects = {r[0] for r in conn.execute("SELECT DISTINCT client_id FROM projects WHERE client_id IS NOT NULL "
                                                     "AND deleted_at IS NULL").fetchall()}
        for r in conn.execute("SELECT id, area FROM clients").fetchall():
            if r[0] not in with_projects and (r[1] or s.default) == s.area:
                out.add(r[0])
            elif r[1] == s.area:
                out.add(r[0])
    return out


def contact_ok(c: Optional[dict[str, Any]], cids: Optional[set[int]] = None) -> bool:
    if c is None or not current():
        return True
    cids = client_ids() if cids is None else cids
    if c.get("client_id"):
        return c["client_id"] in cids
    s = _snap()
    return (c.get("area") or s.default) == s.area


def contacts(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    items = list(items or [])
    if not current():
        return items
    cids = client_ids()
    return [c for c in items if contact_ok(c, cids)]


def crm_rows(items: Optional[Iterable[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Activities, follow-ups and feed items: by their project, else their client, else their contact, else their
    own workspace. Rows that aren't dicts pass through untouched."""
    items = list(items or [])
    s = _snap()
    if s is None:
        return items
    cids = client_ids() or set()
    with db._lock:
        contact_client = {r[0]: (r[1], r[2]) for r in db.get_conn().execute("SELECT id, client_id, area FROM contacts").fetchall()}

    def ok(r: dict[str, Any]) -> bool:
        pid = r.get("project_id")
        if pid is not None and pid in s.project_area:
            return s.project_area[pid] == s.area
        if pid is not None and pid == s.general_id and r.get("task_id") and not r.get("client_id"):
            return task_ok(r.get("task_id"))
        if r.get("client_id"):
            return r["client_id"] in cids
        if r.get("contact_id") and r["contact_id"] in contact_client:
            cl, own = contact_client[r["contact_id"]]
            return cl in cids if cl else (own or s.default) == s.area
        if r.get("task_id"):
            return task_ok(r["task_id"])
        return (r.get("area") or s.default) == s.area

    return [r for r in items if not isinstance(r, dict) or ok(r)]


def clients(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    items = list(items or [])
    cids = client_ids()
    return items if cids is None else [c for c in items if c.get("id") in cids]


# ---------------------------------------------------------------- checks in SQL

def task_sql(alias: str = "t") -> tuple[str, list[Any]]:
    """A WHERE fragment keeping tasks (alias = the tasks table) in the workspace, and its parameters."""
    s = _snap()
    if s is None:
        return "1=1", []
    return _row_sql(s, alias)


def row_sql(alias: str, project_col: str = "project_id", has_area: bool = True) -> tuple[str, list[Any]]:
    """The same for any table with a project id column and (has_area) an `area` column."""
    s = _snap()
    if s is None:
        return "1=1", []
    return _row_sql(s, alias, project_col, has_area)


def _row_sql(s: _Snapshot, alias: str, project_col: str = "project_id", has_area: bool = True) -> tuple[str, list[Any]]:
    pc = f"{alias}.{project_col}" if alias else project_col
    ac = f"{alias}.area" if alias else "area"
    others = sorted(s.project_area)
    inside = sorted(s.pids)
    own = f"COALESCE({ac}, ?)" if has_area else "?"
    parts, args = [], []
    if inside:
        parts.append(f"{pc} IN ({','.join('?' * len(inside))})")
        args += inside
    # no real project (General, none, or one erased for good): the row's own workspace
    not_real = f"({pc} IS NULL" + (f" OR {pc} NOT IN ({','.join('?' * len(others))})" if others else "") + ")"
    parts.append(f"({not_real} AND {own} = ?)")
    args += others + [s.default, s.area]
    return "(" + " OR ".join(parts) + ")", args


def own_area_sql(alias: str = "") -> tuple[str, list[Any]]:
    """For a table with an `area` column but no project (assistant_activity, reminders, den_recipes...)."""
    s = _snap()
    if s is None:
        return "1=1", []
    ac = f"{alias}.area" if alias else "area"
    return f"COALESCE({ac}, ?) = ?", [s.default, s.area]


def task_id_sql(col: str) -> tuple[str, list[Any]]:
    """WHERE fragment: `col` (a task id column) names a task in the workspace."""
    sql, args = task_sql("st")
    if sql == "1=1":
        return "1=1", []
    return f"{col} IN (SELECT st.id FROM tasks st WHERE {sql})", args


# ---------------------------------------------------------------- one item by its address

# Paths that name one item. Checked for every method: reading, changing or deleting.
_ITEM_PATHS = [
    (re.compile(r"^/(?:tasks|den/chats|den/tasks|den/work/tasks|messages)/(\d+)(?:/|$)"), "task"),
    (re.compile(r"^/(?:projects|den/projects)/(\d+)(?:/|$)"), "project"),
    (re.compile(r"^/approvals/(\d+)(?:/|$)"), "approval"),
    (re.compile(r"^/clients/(\d+)(?:/|$)"), "client"),
]


def item_visible(path: str) -> bool:
    for rx, kind in _ITEM_PATHS:
        m = rx.match(path)
        if not m:
            continue
        n = int(m.group(1))
        if kind == "task":
            t = db.get_task(n)
            return t is None or row_ok(t)
        if kind == "project":
            p = db.get_project(n)
            return p is None or project_ok(p)
        if kind == "approval":
            a = db.get_approval(n) if hasattr(db, "get_approval") else None
            return a is None or task_ok(a.get("task_id"))
        if kind == "client":
            cids = client_ids()
            return cids is None or n in cids or db.get_client(n) is None
    return True


# ---------------------------------------------------------------- the middleware

_AREA_RE = re.compile(r"^[a-z0-9-]{1,40}$")


class ScopeMiddleware:
    """Plain ASGI so the workspace reaches sync and async handlers alike (thread pools copy the context)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        area = None
        for k, v in scope.get("headers") or []:
            if k == HEADER:
                area = v.decode("latin-1").strip().lower()
                break
        if area is None:   # links the page opens directly (a download, an export) put it in the address
            m = re.search(r"(?:^|&)den_area=([a-z0-9-]+)", (scope.get("query_string") or b"").decode("latin-1"))
            area = m.group(1) if m else None
        if not area or area == "all" or not _AREA_RE.match(area):
            return await self.app(scope, receive, send)
        token = _AREA.set(area)
        try:
            if not item_visible(scope.get("path") or ""):
                body = json.dumps({"detail": "Not in this workspace"}).encode()
                await send({"type": "http.response.start", "status": 404,
                            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                await send({"type": "http.response.body", "body": body})
                return
            await self.app(scope, receive, send)
        finally:
            _AREA.reset(token)
