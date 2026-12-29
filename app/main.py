from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import RedirectResponse

from .database import Base, engine
from .deps import APIError
from .routers import auth, products


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # hanya membuat tabel yang belum ada
    yield


app = FastAPI(
    title="Products REST API",
    version="1.0.0",
    description="Login lewat `POST /api/auth/login`, salin `authentication_token`, "
                "lalu tempel di tombol **Authorize** (tanpa kata Bearer).",
    lifespan=lifespan,
    swagger_ui_parameters={"persistAuthorization": True},
)
app.include_router(auth.router)
app.include_router(products.router)


@app.exception_handler(APIError)
def api_error(request: Request, exc: APIError):
    body = {"message": exc.message}
    if exc.message != "Unauthenticated.":
        body = {"success": False, **body}
    return JSONResponse(body, exc.status)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, exc: RequestValidationError):
    errors: dict[str, list[str]] = {}
    for e in exc.errors():
        loc = [str(x) for x in e["loc"][1:]]
        field = ".".join(loc) or ("password" if "confirmation" in e["msg"] else "body")
        message = e["msg"].removeprefix("Value error, ")
        if e["type"] == "missing":
            message = f"The {field} field is required."
        errors.setdefault(field, []).append(message)
    return JSONResponse(
        {"success": False, "message": "Validation failed", "errors": errors}, 400)


@app.get("/up", tags=["Health"])
def health():
    return {"status": "ok"}


default_openapi = app.openapi


def openapi():
    """Buang respons 422 bawaan: API ini mengembalikan 400."""
    schema = default_openapi()
    for path in schema["paths"].values():
        for operation in path.values():
            operation["responses"].pop("422", None)
    return schema


app.openapi = openapi

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")
