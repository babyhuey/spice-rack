import os
import secrets
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException, Path as PathParam, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import catalog, store
from app.names import clean, fold

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SUGGESTION_LIMIT = 8
SpiceId = Annotated[int, PathParam(ge=1, le=2**63 - 1)]


def create_app(db_path: str, user: str, password: str) -> FastAPI:
    conn = store.connect(db_path)
    templates = Jinja2Templates(directory=BASE_DIR / "templates")
    basic = HTTPBasic(realm="Spice Rack", auto_error=False)
    expected_user, expected_password = user.encode(), password.encode()
    static_files = {p.name for p in STATIC_DIR.iterdir() if p.is_file()}

    async def require_auth(creds: HTTPBasicCredentials | None = Depends(basic)) -> None:
        user_ok = password_ok = False
        if creds is not None:
            user_ok = secrets.compare_digest(creds.username.encode(), expected_user)
            password_ok = secrets.compare_digest(creds.password.encode(), expected_password)
        if not (user_ok and password_ok):
            raise HTTPException(
                status_code=401,
                detail="Login required.",
                headers={"WWW-Authenticate": 'Basic realm="Spice Rack"'},
            )

    async def require_htmx(request: Request) -> None:
        if request.headers.get("HX-Request") != "true":
            raise HTTPException(status_code=403, detail="HX-Request header required")

    def in_low_view(request: Request) -> bool:
        current = request.headers.get("HX-Current-URL", "")
        return parse_qs(urlsplit(current).query).get("low") == ["1"]

    def render(request: Request, template: str, /, status_code: int = 200, headers=None, **ctx):
        ctx.setdefault("low_view", in_low_view(request))
        ctx["low_count"] = store.low_count(conn)
        ctx["list_count"] = len(store.shopping_list(conn))
        return templates.TemplateResponse(
            request, template, ctx, status_code=status_code, headers=headers
        )

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(store.NotFound)
    async def not_found(request: Request, exc: store.NotFound):
        return PlainTextResponse("That spice no longer exists.", status_code=404)

    @app.exception_handler(ValueError)
    async def bad_value(request: Request, exc: ValueError):
        return PlainTextResponse(str(exc), status_code=400)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return PlainTextResponse(str(exc.detail), status_code=exc.status_code, headers=exc.headers)

    @app.middleware("http")
    async def deny_framing(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    # Handlers are async so they all run on the event-loop thread, which is what
    # lets them share the single sqlite connection without a lock.
    reads = APIRouter(dependencies=[Depends(require_auth)])
    writes = APIRouter(dependencies=[Depends(require_auth), Depends(require_htmx)])

    @reads.get("/static/{filename}")
    async def static(filename: str):
        if filename not in static_files:
            raise HTTPException(status_code=404)
        return FileResponse(STATIC_DIR / filename)

    @reads.get("/")
    async def index(request: Request, low: str = ""):
        low_view = low == "1"
        spices = store.list_spices(conn, low_only=low_view)
        return render(request, "index.html", spices=spices, low_view=low_view)

    @reads.get("/search")
    async def search(request: Request, q: str = ""):
        if not fold(q):
            spices = store.list_spices(conn, low_only=in_low_view(request))
            return render(request, "search.html", blank=True, spices=spices)
        owned = store.owned_keys(conn)
        return render(
            request,
            "search.html",
            spices=store.list_spices(conn, query=q),
            suggestions=catalog.suggest(q, owned, SUGGESTION_LIMIT),
            add_name=None if fold(q) in owned or catalog.contains(q) else clean(q),
        )

    @reads.get("/new")
    async def new(request: Request, name: str = ""):
        return render(request, "new.html", name=catalog.canonical(name))

    @reads.get("/spices/{spice_id}")
    async def row(request: Request, spice_id: SpiceId):
        return render(request, "row.html", spice=store.get_spice(conn, spice_id))

    @reads.get("/spices/{spice_id}/edit")
    async def edit(request: Request, spice_id: SpiceId):
        return render(request, "edit.html", spice=store.get_spice(conn, spice_id))

    @reads.get("/list")
    async def shopping(request: Request):
        return render(request, "shopping.html", items=store.shopping_list(conn))

    @writes.post("/spices")
    async def create(request: Request, name: str = Form(""), size: str = Form("")):
        spice, _ = store.add_spice(conn, catalog.canonical(name), size)
        low_view = in_low_view(request)
        # HX-Reswap replaces the form's whole hx-swap, so the swap delay has to be repeated here.
        headers = None if low_view else {"HX-Reswap": f"innerHTML swap:300ms show:#spice-{spice['id']}:top"}
        return render(
            request,
            "list.html",
            headers=headers,
            spices=store.list_spices(conn, low_only=low_view),
            highlight_id=spice["id"],
        )

    @writes.post("/spices/{spice_id}/level")
    async def change_level(request: Request, spice_id: SpiceId, level: str = Form("")):
        return render(request, "row.html", spice=store.set_level(conn, spice_id, level), oob=True)

    @writes.post("/spices/{spice_id}/list")
    async def put_on_list(request: Request, spice_id: SpiceId):
        return render(request, "row.html", spice=store.add_to_list(conn, spice_id), oob=True)

    @writes.post("/spices/{spice_id}")
    async def save(
        request: Request, spice_id: SpiceId, name: str = Form(""), size: str = Form("")
    ):
        try:
            spice = store.update_spice(conn, spice_id, catalog.canonical(name), size)
        except store.DuplicateName:
            return render(
                request,
                "edit_error.html",
                status_code=409,
                headers={"HX-Retarget": f"#edit-error-{spice_id}", "HX-Reswap": "innerHTML"},
            )
        return render(request, "row.html", spice=spice)

    @writes.post("/spices/{spice_id}/delete")
    async def delete(request: Request, spice_id: SpiceId):
        store.delete_spice(conn, spice_id)
        return render(request, "list.html", spices=store.list_spices(conn, low_only=in_low_view(request)))

    @writes.post("/list/{spice_id}/bought")
    async def bought(request: Request, spice_id: SpiceId):
        store.mark_bought(conn, spice_id)
        return render(request, "shopping_items.html", items=store.shopping_list(conn))

    @writes.post("/list/{spice_id}/remove")
    async def remove(request: Request, spice_id: SpiceId):
        store.remove_from_list(conn, spice_id)
        return render(request, "shopping_items.html", items=store.shopping_list(conn))

    app.include_router(reads)
    app.include_router(writes)
    return app


def app_from_env() -> FastAPI:
    user = os.environ.get("SPICE_USER", "")
    if not user:
        raise SystemExit("SPICE_USER must be set")
    password = os.environ.get("SPICE_PASSWORD", "")
    if not password:
        raise SystemExit("SPICE_PASSWORD must be set")
    if not user.isascii():
        raise SystemExit("SPICE_USER must contain only ASCII characters")
    if not password.isascii():
        raise SystemExit("SPICE_PASSWORD must contain only ASCII characters")
    return create_app(os.environ.get("SPICE_DB", "/data/spices.db"), user, password)
