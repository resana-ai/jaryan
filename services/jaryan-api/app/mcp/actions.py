"""What a person can do on the pages and an agent can do for them: one row for each action.

A row names the REST route. The tool takes the route's own fields and calls that route inside this process with the
caller's token, so permission, validation, limits and history are the same code as for the page. ``NO_TOOL`` says why
the other routes have none. ``tests/test_actions.py`` fails when a route is in neither, and ``docs/agent-actions.md``
is written from this file by ``scripts/write-contracts.py``.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from inspect import Parameter, Signature, signature
from typing import Annotated, Any, Literal, get_args, get_origin

import httpx
from fastapi import FastAPI
from fastapi.params import Param
from fastapi.routing import APIRoute, RouteContext, iter_route_contexts
from jaryan_common import errors
from jaryan_common.core_auth import Principal
from jaryan_common.core_client import CoreError, path_id
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field, StrictBool

from app.core.config import settings
from app.mcp.auth import caller, outward_gate
from app.mcp.auth import sent as sent_by
from app.mcp.parts import Part, part_of

Class = Literal["read", "write", "outward"]


@dataclass(frozen=True)
class Action:
    name: str
    route: str  # "PATCH /v1/alerts/{alert_id}"
    kind: Class
    scope: str
    about: str  # the first sentence says the action in the words people use: Core finds tools by them
    page: str  # where the person sees it; {names} come from the arguments, the answer or, in a list, the row
    undo: str | None = None
    before: str | None = None  # read first: the answer then holds what was there, so that it can be put back
    fixed: dict[str, Any] = field(default_factory=dict)  # sent always, and not offered
    leave_out: tuple[str, ...] = ()
    check: Callable[[dict[str, Any], Any], None] | None = None


def _keeps_everything(sent: dict[str, Any], before: Any) -> None:
    """Without a lane its cards move, and without a field what it held is gone: that is for the person to press."""
    for part in ("lanes", "fields"):
        gone = {row["key"] for row in before[part]} - {row.get("key") for row in sent.get(part) or []}
        if gone:
            raise ToolError(
                f"needs-the-person: this would remove {part} {sorted(gone)}. Send all of them, or give the person "
                f"{_address('/tracker/board')} to remove them there."
            )


ACTIONS = (
    # search
    Action(
        "search_other_sites",
        "GET /v1/wider-jobs",
        "read",
        "jaryan.jobs:read",
        "Search job sites outside Jaryan and freelance projects. Each find links to the site it is on; to keep one, "
        "call track_application with its address. ready false means that this search is not switched on here.",
        "/jobs/wider",
        leave_out=("live",),
    ),
    Action(
        "list_saved_searches",
        "GET /v1/me/searches",
        "read",
        "jaryan.alerts:read",
        "List the searches the person keeps under a name.",
        "/jobs",
    ),
    Action(
        "keep_search",
        "POST /v1/me/searches",
        "write",
        "jaryan.alerts:write",
        "Keep a search under a name, to run it again later. At most twenty.",
        "/jobs",
        undo="forget_search",
    ),
    Action(
        "forget_search",
        "DELETE /v1/me/searches/{search_id}",
        "write",
        "jaryan.alerts:write",
        "Delete a saved search. The answer holds what it was.",
        "/jobs",
        undo="keep_search with these values",
        before="/v1/me/searches",
    ),
    # jobs
    Action(
        "unsave_job",
        "DELETE /v1/me/saved/{job_id}",
        "write",
        "jaryan.saved:write",
        "Remove a job from the saved jobs.",
        "/saved",
        undo="save_job",
    ),
    Action(
        "restore_job",
        "DELETE /v1/me/saved/dismissed/{job_id}",
        "write",
        "jaryan.saved:write",
        "Undo dismiss_job: alerts may bring this job again.",
        "/jobs/{job_id}",
        undo="dismiss_job",
    ),
    Action(
        "report_job",
        "POST /v1/jobs/{job_id}/reports",
        "outward",
        "jaryan.jobs:read",
        "Report a job posting to the Resana team as a scam, wrong, closed or discriminatory. Only when the person asks "
        "for it: a person at Resana reads the report. Always include anonymous as a boolean. Use true for an "
        "anonymous report or false to leave it unmarked. If the person has not chosen, ask before reporting.",
        "/jobs/{job_id}",
    ),
    # alerts
    Action(
        "list_alerts",
        "GET /v1/alerts",
        "read",
        "jaryan.alerts:read",
        "List the person's job alerts, with what each looks for and how often it writes.",
        "/alerts/{id}",
    ),
    Action(
        "preview_alert",
        "POST /v1/alerts/preview",
        "read",
        "jaryan.alerts:read",
        "Count how many jobs of the last seven days an alert would have found, before it is made. salary_min is a "
        "month's pay in rial, in full digits: 25 million toman is 250000000.",
        "/alerts/new",
    ),
    Action(
        "update_alert",
        "PATCH /v1/alerts/{alert_id}",
        "write",
        "jaryan.alerts:write",
        "Change a job alert, pause it with active false or start it again with active true. filters replaces all "
        "filters of the alert. salary_min is a month's pay in rial, in full digits: 25 million toman is 250000000.",
        "/alerts/{alert_id}",
        undo="update_alert with the values in before",
        before="/v1/alerts/{alert_id}",
    ),
    # application cards
    Action(
        "get_application",
        "GET /v1/me/tracker/{item_id}",
        "read",
        "jaryan.tracker:read",
        "Read one application card with its notes, contact, dates, tags and own fields.",
        "/tracker/{item_id}",
    ),
    Action(
        "get_application_history",
        "GET /v1/me/tracker/{item_id}/history",
        "read",
        "jaryan.tracker:read",
        "Show the history of an application card: each step, when and by whom.",
        "/tracker/{item_id}",
    ),
    Action(
        "list_application_files",
        "GET /v1/me/tracker/{item_id}/files",
        "read",
        "jaryan.tracker:read",
        "List the files kept on an application card. The person opens and adds files on the card's page.",
        "/tracker/{item_id}",
    ),
    Action(
        "update_application",
        "PATCH /v1/me/tracker/{item_id}",
        "write",
        "jaryan.tracker:write",
        "Change an application card: stage or lane, interview time, next step, tags, contact, resume version, title, "
        "notes or own fields. notes and extra replace what is there; to add a note use track_application.",
        "/tracker/{item_id}",
        undo="update_application with the values in before",
        before="/v1/me/tracker/{item_id}",
    ),
    Action(
        "archive_application",
        "DELETE /v1/me/tracker/{item_id}",
        "write",
        "jaryan.tracker:write",
        "Archive an application card, to take it off the board. Nothing is deleted.",
        "/tracker/{item_id}",
        undo="restore_application",
    ),
    Action(
        "restore_application",
        "POST /v1/me/tracker/{item_id}/restore",
        "write",
        "jaryan.tracker:write",
        "Put an archived application card back on the board.",
        "/tracker/{item_id}",
        undo="archive_application",
    ),
    Action(
        "count_applications",
        "GET /v1/me/tracker/stats",
        "read",
        "jaryan.tracker:read",
        "Count the application cards in each stage.",
        "/tracker",
    ),
    Action(
        "get_application_report",
        "GET /v1/me/tracker-report",
        "read",
        "jaryan.tracker:read",
        "Report what came of the applications: replies, interviews and offers by source, resume version and week. Each "
        "table holds the rows with the most applications: groups says how many there are, and rows asks for more.",
        "/tracker?view=report",
    ),
    Action(
        "get_next_steps",
        "GET /v1/me/advice",
        "read",
        "jaryan.tracker:read",
        "Suggest what to do next for the job search: interviews to prepare, answers that are due, applications without "
        "a reply. By rules, the four most pressing; hide_next_step makes room for the next.",
        "/tracker",
    ),
    Action(
        "hide_next_step",
        "POST /v1/me/advice/hidden",
        "write",
        "jaryan.tracker:write",
        "Hide one suggestion of get_next_steps that the person does not want, by its key.",
        "/tracker",
    ),
    # board
    Action(
        "get_board",
        "GET /v1/me/pipeline",
        "read",
        "jaryan.tracker:read",
        "Read the lanes and own fields of the person's application board.",
        "/tracker/board",
    ),
    Action(
        "update_board",
        "PUT /v1/me/pipeline",
        "write",
        "jaryan.tracker:write",
        "Change the application board: add, rename, colour or reorder lanes and own fields. Send the whole board as "
        "get_board gave it, with the change and its version; a new lane or field has no key.",
        "/tracker/board",
        undo="update_board with the values in before",
        before="/v1/me/pipeline",
        check=_keeps_everything,
    ),
    # reminders and other products
    Action(
        "list_reminders",
        "GET /v1/me/reminders",
        "read",
        "jaryan.tracker:read",
        "List the person's reminders, the next one first.",
        "/tracker?view=reminders",
    ),
    Action(
        "create_reminder",
        "POST /v1/me/reminders",
        "write",
        "jaryan.tracker:write",
        "Set a reminder for the person at a date and time, for an application card or on its own. A time without an "
        "offset is Tehran time.",
        "/tracker?view=reminders",
        undo="delete_reminder",
    ),
    Action(
        "update_reminder",
        "PATCH /v1/me/reminders/{reminder_id}",
        "write",
        "jaryan.tracker:write",
        "Move a reminder to another time or change its text.",
        "/tracker?view=reminders",
        undo="update_reminder with the values in before",
        before="/v1/me/reminders/{reminder_id}",
    ),
    Action(
        "delete_reminder",
        "DELETE /v1/me/reminders/{reminder_id}",
        "write",
        "jaryan.tracker:write",
        "Delete a reminder. The answer holds what it was.",
        "/tracker?view=reminders",
        undo="create_reminder with these values",
        before="/v1/me/reminders/{reminder_id}",
    ),
    Action(
        "list_linked_events",
        "GET /v1/me/outside",
        "read",
        "jaryan.tracker:read",
        "List what other Resana products told the tracker: meetings of Vaght, practice in Sohbat, applications of "
        "Jooya, offers.",
        "/tracker",
    ),
    Action(
        "link_interview",
        "PUT /v1/me/tracker/{item_id}/meeting",
        "write",
        "jaryan.tracker:write",
        "Make a meeting booked in Vaght the interview of an application card. booking_id is a ref_id of "
        "list_linked_events. It books nothing.",
        "/tracker/{item_id}",
        undo="update_application with the values in before",
        before="/v1/me/tracker/{item_id}",
    ),
    Action(
        "compare_offer",
        "POST /v1/me/tracker/{item_id}/offer-handover",
        "write",
        "jaryan.tracker:write",
        "Compare a job offer in Separ: gives a link that opens the offer of this card there, for this person only. "
        "The card must be at the offer stage.",
        "/tracker/{item_id}",
    ),
)

# The hand-written tools of tools.py, and the routes whose work they do.
BY_HAND = {
    "search_jobs": ["GET /v1/jobs", "POST /v1/jobs/search"],
    "get_job": ["GET /v1/jobs/{job_id}"],
    "save_job": ["POST /v1/me/saved"],
    "dismiss_job": ["PUT /v1/me/saved/dismissed/{job_id}"],
    "create_alert": ["POST /v1/alerts"],
    "track_application": ["POST /v1/me/tracker"],
    "list_saved_jobs": ["GET /v1/me/saved"],
    "list_tracked_applications": ["GET /v1/me/tracker"],
    "search_records": ["GET /v1/me/tracker"],
}

STAFF = "for staff of Resana only: no agent gets this permission"
SETTINGS = "open_page: settings and personal data are for the person alone, no agent gets this permission"
NO_TOOL = {
    "DELETE /v1/alerts/{alert_id}": "open_page: deletes for good. update_alert pauses it",
    "DELETE /v1/me/pipeline": "open_page: deletes what the person's own fields held",
    "DELETE /v1/me/tracker/{item_id}/files/{file_id}": "open_page: deletes for good",
    "POST /v1/me/tracker/{item_id}/files": "raw file bytes",
    "GET /v1/me/tracker/{item_id}/files/{file_id}/link": "raw file bytes: the person opens the file on the card",
    "POST /v1/me/tracker/import": "raw file bytes: the agent adds pasted rows with track_application",
    "GET /v1/me/tracker.csv": "raw file bytes: the button is on the list view of the tracker",
    "GET /v1/me/calendar.ics": "raw file bytes: the button is on the calendar view of the tracker",
    "GET /v1/me/calendar-feed": "open_page: the address of the calendar is a secret",
    "POST /v1/me/calendar-feed": "open_page: the address of the calendar is a secret",
    "DELETE /v1/me/calendar-feed": "open_page: the address of the calendar is a secret",
    "GET /v1/calendar-feeds/{token}": "read by calendar apps",
    "GET /v1/alerts/{alert_id}": "list_alerts has the same fields",
    "GET /v1/me/reminders/{reminder_id}": "list_reminders has the same fields",
    "GET /v1/me/saved/dismissed": "only ids, for the marks on a page",
    "POST /v1/jobs/read-sentence": "the agent reads the sentence itself and calls search_jobs",
    "POST /v1/jobs/batch-get": "for other services",
    "POST /v1/jobs/{job_id}/click": "counts a click: the person follows out_url",
    "GET /v1/jobs/{job_id}/out": "the address behind out_url",
    "GET /v1/me/siblings": "addresses for links on the pages",
    "GET /v1/offer-handovers/{handover_id}": "for Separ, with the person's own token",
    "GET /v1/me": "core.whoami",
    "GET /v1/me/entitlements": SETTINGS,
    "GET /v1/me/integrations": SETTINGS,
    "PUT /v1/me/integrations/{kind}": SETTINGS,
    "DELETE /v1/me/integrations/{kind}": SETTINGS,
    "GET /v1/me/export.json": SETTINGS,
    "DELETE /v1/me": SETTINGS,
    "GET /v1/settings": SETTINGS,
    "PATCH /v1/settings": SETTINGS,
    "GET /v1/review/queue": STAFF,
    "GET /v1/review/stats": STAFF,
    "GET /v1/review/queue/{job_id}": STAFF,
    "POST /v1/review/queue/{job_id}/assign": STAFF,
    "POST /v1/review/queue/{job_id}/decision": STAFF,
    "GET /v1/sources/stats": STAFF,
    # the sources service
    "GET /v1/sources": "open_page: a public page",
    "GET /v1/sources/{slug}": "open_page: a public page",
    "GET /v1/sources/mine": "open_page: only the person can prove a source is theirs",
    "POST /v1/sources/{source_id}/claim": "open_page: only the person can prove a source is theirs",
    "GET /v1/sources/{source_id}/claim/status": "open_page: only the person can prove a source is theirs",
    "POST /v1/sources/{source_id}/claim/verify": "open_page: only the person can prove a source is theirs",
    "POST /v1/sources/{source_id}/opt-out": "open_page: takes every job of a source out of Jaryan",
    "GET /v1/sources/{source_id}/opt-out/status": "open_page: only the person can prove a source is theirs",
    "POST /v1/sources/read-posting": "the agent reads pasted text itself and calls track_application",
    "GET /v1/ops/sources": STAFF,
    "POST /v1/ops/sources": STAFF,
    "PATCH /v1/ops/sources/{source_id}": STAFF,
    "PUT /v1/ops/sources/{source_id}/policy": STAFF,
    "POST /v1/ops/sources/{source_id}/opt-out": STAFF,
}

PAGES = {
    "delete_alert": "/alerts/{id}",
    "delete_application_file": "/tracker/{id}",
    "reset_board": "/tracker/board",
    "settings": "/account",
    "connect_products": "/account",
    "calendar_address": "/account",
    "export_my_data": "/account",
    "delete_my_data": "/account",
    "my_sources": "/my-sources",
    "sources": "/sources",
    "add_file": "/tracker/{id}",
    "import_spreadsheet": "/tracker/new",
    "download_applications": "/tracker?view=list",
}
Page = Literal[
    "delete_alert", "delete_application_file", "reset_board", "settings", "connect_products", "calendar_address",
    "export_my_data", "delete_my_data", "my_sources", "sources", "add_file", "import_spreadsheet",
    "download_applications",
]  # fmt: skip
OPEN_PAGE = (
    "Give the person the page for what only they may do: delete an alert or a file, reset the board, change settings, "
    "connect other products, get the calendar address, export or delete their data, claim a source, "
    "add a file, import a "
    "spreadsheet. It changes nothing: the person presses the button there."
)
SCOPES = {a.name: a.scope for a in ACTIONS} | {"open_page": "jaryan.jobs:read"}
CLASSES: dict[str, str] = {a.name: a.kind for a in ACTIONS} | {"open_page": "read"}

# what the person can do about a refusal
HELP = {
    "version-conflict": "It changed meanwhile. Read it again, then repeat the change with the new version.",
    "tracker-limit-reached": "Offer to archive a card the person no longer needs; archive nothing without asking.",
    "alert-quota-exceeded": "Offer a daily or weekly alert instead.",
    "reminder-limit-reached": "Offer to delete a reminder the person no longer needs.",
    "search-limit-reached": "Offer to forget a search the person no longer needs.",
    "channel-not-linked": "Use in_app or email.",
    "invalid-time": "Ask the person for a time that is still to come.",
    "rate-limited": "Wait a minute, then try once more.",
    "core-unavailable": "Try again later; the page works by hand meanwhile.",
    "forbidden": "The person has not given this agent that permission.",
}


def _address(path: str) -> str:
    return f"{settings.PUBLIC_WEB_URL.rstrip('/')}{path}"


def _page(template: str, values: dict[str, Any]) -> str:
    names = re.findall(r"{(\w+)}", template)
    if any(not values.get(name) for name in names):
        template = template.split("/{", 1)[0]
    return _address(template.format(**{name: values.get(name) for name in names}))


def _optional(kind: Any, limits: list[Any], about: str | None, *, needed: bool) -> Any:
    kind = Annotated[kind, *limits] if limits else kind
    return Annotated[kind if needed else kind | None, Field(description=about)]


def _fields(route: RouteContext, action: Action) -> tuple[list[Parameter], set[str], bool]:
    """The route's own path, query and body fields as parameters of the tool. What is not given is not sent."""
    found: list[Parameter] = []
    query: set[str] = set()
    clears = False

    def add(name: str, kind: Any, limits: list[Any], about: str | None, *, needed: bool) -> None:
        if name in action.leave_out or name in action.fixed:
            return
        shape = _optional(kind, limits, about, needed=needed)
        default = Parameter.empty if needed else None
        found.append(Parameter(name, Parameter.KEYWORD_ONLY, annotation=shape, default=default))

    asked = {f.name for f in route.dependant.query_params}
    for name, given in signature(route.endpoint, eval_str=True).parameters.items():
        kind, marks = given.annotation, []
        if get_origin(kind) is Annotated:
            kind, *marks = get_args(kind)
        if name in route.param_convertors:
            add(name, str, [], None, needed=True)
        elif name in asked:
            query.add(name)
            limits = [one for m in marks for one in (m.metadata if isinstance(m, Param) else [m])]
            about = next((m.description for m in marks if isinstance(m, Param) and m.description), None)
            add(name, kind, limits, about, needed=given.default is Parameter.empty)
        elif isinstance(kind, type) and issubclass(kind, BaseModel) and not issubclass(kind, Principal):
            for key, info in kind.model_fields.items():
                if action.name == "report_job" and key == "anonymous":
                    # A web form has a visible choice. An agent must not inherit its default silently.
                    add(
                        key,
                        StrictBool,
                        [],
                        "Mark this report as anonymous. Always supply the person's explicit choice.",
                        needed=True,
                    )
                else:
                    add(key, info.annotation, info.metadata, info.description, needed=info.is_required())
            clears = "PATCH" in route.methods
    if clears:
        names = Annotated[list[str] | None, Field(description="Names of fields to empty")]
        found.append(Parameter("clear", Parameter.KEYWORD_ONLY, annotation=names, default=None))
    return found, query, clears


def _refusal(answer: httpx.Response) -> ToolError:
    try:
        said = answer.json()
    except ValueError:
        said = {}
    slug = str(said.get("type", "")).rsplit("/", 1)[-1] or f"status-{answer.status_code}"
    why = said.get("detail") or said.get("title") or "refused"
    if wrong := said.get("errors"):
        why = "; ".join(f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}" for e in wrong[:5])
    limit = f" (limit {said['limit']})" if "limit" in said else ""
    help_ = HELP.get(slug)
    return ToolError(f"{slug}: {why}{limit}" + (f". {help_}" if help_ else ""))


def _inside() -> FastAPI:
    """The same routes, without the outside of the server: only this process can call it."""
    from app.handlers import router

    app = FastAPI(openapi_url=None)
    errors.install(app)
    app.include_router(router, prefix="/v1")
    return app


def routes_of(app: FastAPI) -> dict[str, RouteContext]:
    found = [r for r in iter_route_contexts(app.routes) if isinstance(r.route, APIRoute)]
    return {f"{method} {r.path}": r for r in found for method in r.methods or ()}


def _has_rows(route: RouteContext) -> bool:
    """Whether the route answers with a list, or with one under ``items``."""
    model = getattr(route.route, "response_model", None)
    return get_origin(model) is list or "items" in getattr(model, "model_fields", {})


def _listed(action: Action, answer: Any, part: int) -> Any:
    """One part of the rows, each with the address of its page."""
    key = "items" if isinstance(answer, dict) and isinstance(answer.get("items"), list) else None
    rows = answer if isinstance(answer, list) else answer[key] if key else None
    if rows is None:
        return None
    names = re.findall(r"{(\w+)}", action.page)
    rest = {k: v for k, v in answer.items() if k != key} if key else {}
    held, said = part_of(rows, part, rest.get("total", len(rows)))
    shown = [
        {**row, "url": _page(action.page, row)} if names and row.get(names[0]) and "url" not in row else row
        for row in held
    ]
    return {**rest, "items": shown, **said}


def in_address(name: str, value: Any) -> str:
    """One value inside an address. ``../x`` or ``x?y=1`` would reach another route than the one this tool names."""
    try:
        return path_id(name, value)
    except CoreError as exc:
        raise ToolError(f"invalid-request: {name} is not an id. Nothing was changed") from exc


def _tool(app: FastAPI, action: Action, route: RouteContext) -> Callable[..., Any]:
    parameters, query, clears = _fields(route, action)
    method, path = action.route.split(" ", 1)
    in_path = set(re.findall(r"{(\w+)}", path))
    if listing := action.kind == "read" and _has_rows(route):
        parameters.append(Parameter("part", Parameter.KEYWORD_ONLY, annotation=Part, default=1))

    async def run(ctx: Context, **given: Any) -> dict[str, Any]:
        principal = await caller(ctx, action.scope)
        part = given.pop("part") if listing else 1
        request = ctx.request_context.request
        kept = ("authorization", "x-resana-org", "accept-language")
        headers = {name: request.headers[name] for name in kept if name in request.headers}
        sent = {k: v for k, v in given.items() if v is not None and k != "clear"} | action.fixed
        if clears:
            sent |= {name: None for name in given.get("clear") or []}
        where = {name: in_address(name, sent.pop(name)) for name in in_path}
        if action.name == "report_job":
            # The SDK may parse strings before running Pydantic. The approval payload must
            # contain the very same boolean the REST handler receives.
            raw = sent_by(ctx).get("anonymous")
            if type(raw) is not bool or raw is not given.get("anonymous"):
                raise ToolError("invalid-request: say whether the report is anonymous using a boolean")
        asked = {k: v for k, v in sent.items() if k in query}
        body = _json({k: v for k, v in sent.items() if k not in query})
        inside = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=inside, base_url="http://inside", headers=headers) as client:
            before = None
            if action.before:
                read = await client.get(action.before.format(**where))
                if read.is_error:
                    raise _refusal(read)
                before = read.json()
                if isinstance(before, list):
                    before = next((row for row in before if row["id"] in where.values()), None)
            if action.check:
                action.check(body, before)
            if action.kind == "outward":
                waiting = await outward_gate(
                    principal,
                    tool=f"jaryan.{action.name}",
                    summary=action.about.split(". ")[0],
                    arguments=sent_by(ctx),
                )
                if waiting:
                    return waiting
            answer = await client.request(
                method, path.format(**where), params=asked, json=body if method not in ("GET", "DELETE") else None
            )
            if answer.is_error:
                raise _refusal(answer)
            result = answer.json() if answer.content else {}
            if action.name == "compare_offer":
                result = await _in_separ(client, result)
        if action.kind == "read":
            return _listed(action, result, part) or {**result, "url": _page(action.page, where | result)}
        said: dict[str, Any] = {"done": action.about.split(". ")[0].split(":")[0], **_brief(result)}
        if isinstance(before, dict):
            changed = body if method in ("PATCH", "PUT") and "booking_id" not in body else before
            said["before"] = {k: before[k] for k in changed if k in before and k != "version"}
        said["url"] = result.get("url") or _page(action.page, where | result)
        if action.undo:
            said["undo"] = action.undo
        return said

    run.__name__ = action.name
    context = Parameter("ctx", Parameter.POSITIONAL_OR_KEYWORD, annotation=Context)
    run.__signature__ = Signature([context, *parameters], return_annotation=dict[str, Any])  # type: ignore[attr-defined]
    run.__annotations__ = {"ctx": Context, **{p.name: p.annotation for p in parameters}, "return": dict[str, Any]}
    return run


def _json(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", exclude_unset=True)
    if isinstance(value, dict):
        return {k: _json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json(v) for v in value]
    return (
        value.isoformat() if hasattr(value, "isoformat") else str(value) if hasattr(value, "unicode_string") else value
    )


def _brief(result: dict[str, Any]) -> dict[str, Any]:
    """What a change left behind, without the empty fields and without details of other people."""
    quiet = ("notes", "contact_name", "contact_email", "contact_phone", "user_id", "url")
    return {k: v for k, v in result.items() if v not in (None, [], {}) and k not in quiet}


async def _in_separ(client: httpx.AsyncClient, handover: dict[str, Any]) -> dict[str, Any]:
    siblings = (await client.get("/v1/me/siblings")).json()
    separ = next((s["url"] for s in siblings if s["id"] == "separ"), None)
    if separ is None:
        raise ToolError("unavailable: Separ is not connected here. The card keeps the offer.")
    return {
        "offer": handover["offer"],
        "expires_at": handover["expires_at"],
        "url": f"{separ}/offers?from=jaryan&handover={handover['id']}",
    }


def register(server: MCPServer[Any]) -> None:
    app = _inside()
    routes = routes_of(app)
    for action in ACTIONS:
        server.add_tool(_tool(app, action, routes[action.route]), name=action.name, description=action.about)

    @server.tool(name="open_page", description=OPEN_PAGE)
    async def open_page(
        ctx: Context,
        page: Page,
        id: Annotated[str | None, Field(description="alert_id or item_id", max_length=80)] = None,
    ) -> dict[str, Any]:
        await caller(ctx, SCOPES["open_page"])
        return {
            "url": _page(PAGES[page], {"id": id and in_address("id", id)}),
            "note": "Nothing is changed yet: the person does it on this page.",
        }


def table(hand: dict[str, str]) -> str:
    """``docs/agent-actions.md``."""
    lines = [
        "# What an agent can do in Jaryan",
        "",
        "Written by `scripts/write-contracts.py` from `services/jaryan-api/app/mcp/actions.py`. Do not edit it here.",
        "",
        "A tool calls the same route as the page, with the person's own token. `read` changes nothing, "
        "`write` stays in",
        "the person's account and can be undone, `outward` reaches somebody else "
        "and asks the person first. What deletes",
        "for good or changes settings has no tool: `open_page` gives the person the page where they press the button.",
        "",
        "| Action | Tool | Class |",
        "| --- | --- | --- |",
    ]
    rows = [(route, tool, hand[tool]) for tool, routes in BY_HAND.items() for route in routes]
    rows += [(a.route, a.name, a.kind) for a in ACTIONS]
    lines += [f"| `{route}` | `{tool}` | {kind} |" for route, tool, kind in sorted(rows, key=lambda r: r[1])]
    lines += [
        "| no route | `open_page` | read |",
        "",
        "## Without a tool of their own",
        "",
        "| Action | Reason |",
        "| --- | --- |",
    ]
    lines += [f"| `{route}` | {why} |" for route, why in NO_TOOL.items()]
    return "\n".join(lines) + "\n"
