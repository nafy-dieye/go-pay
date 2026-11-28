"""Point d'entrée : crée l'application et branche les routes."""

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from gopay.errors import installer_gestionnaires
from gopay.graphql_api import graphql_router
from gopay.routers import auth, marchands, operations, wallets
from gopay.temps_reel import router as temps_reel_router
app = FastAPI(
    title="Go Pay API",
    version="1.0.0",
    description="API de transfert d'argent du wallet vers le cash (TD1, ISM Dakar).",
)

installer_gestionnaires(app)
app.include_router(wallets.router)
app.include_router(operations.router)
app.include_router(marchands.router)
app.include_router(temps_reel_router)
app.include_router(graphql_router, prefix="/graphql")
installer_gestionnaires(app)
app.include_router(auth.router)


@app.get("/", include_in_schema=False)
def accueil() -> RedirectResponse:
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["Supervision"])
def health() -> dict[str, str]:
    return {"statut": "ok"}
