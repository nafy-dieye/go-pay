"""Les routes des opérations : transferts, retraits, paiements."""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import StreamingResponse

from gopay.dependencies import AgentOuAdmin, Change, CleIdempotence, Envoyeur, Idempotence, Service, WalletCourant
from gopay.errors import RessourceIntrouvable
from gopay.schemas import (
    PaiementIn,
    RetraitIn,
    RetraitOut,
    TransactionOut,
    TransfertDiasporaIn,
    TransfertDiasporaOut,
    TransfertIn,
    TransfertOut,
)
from gopay.temps_reel import agents

router = APIRouter(prefix="/v1", tags=["Opérations"])


@router.post("/transferts", status_code=201)
def creer_transfert(
    data: TransfertIn,
    wallet: WalletCourant,
    service: Service,
    idem: Idempotence,
    cle: CleIdempotence,
    taches: BackgroundTasks,
) -> TransfertOut:
    def action() -> TransfertOut:
        transfert = service.transferer(wallet, data.beneficiaire_tel, data.montant)
        alerte = {"type": "transfert", "transfert_id": transfert.id, "montant": str(transfert.montant)}
        taches.add_task(agents.diffuser, alerte)  # R14 : jamais le code de retrait
        return TransfertOut.model_validate(transfert)

    return TransfertOut.model_validate(idem.executer(f"transferts:{wallet.id}", cle, data, action))



@router.post("/retraits", status_code=201)
def retirer(data: RetraitIn, service: Service, agent: AgentOuAdmin) -> RetraitOut:
    transfert = service.retirer(data.code_retrait, data.beneficiaire_tel)
    return RetraitOut(transfert_id=transfert.id, montant=transfert.montant, statut="retire")


@router.get("/transferts/{transfert_id}/suivi")
async def suivre_transfert(transfert_id: int, service: Service) -> StreamingResponse:
    transfert = service.repo.transferts.get(transfert_id)
    if transfert is None:
        raise RessourceIntrouvable(f"Aucun transfert avec l'identifiant {transfert_id}.")

    async def evenements() -> AsyncIterator[str]:
        while True:
            yield f"data: {json.dumps({'statut': transfert.statut})}\n\n"
            if transfert.statut == "retire":
                break
            await asyncio.sleep(0.1)

    return StreamingResponse(evenements(), media_type="text/event-stream")


@router.post("/transferts-diaspora", status_code=201)
def creer_transfert_diaspora(
    data: TransfertDiasporaIn,
    wallet: WalletCourant,
    service: Service,
    change: Change,
    idem: Idempotence,
    cle: CleIdempotence,
) -> TransfertDiasporaOut:
    def action() -> TransfertDiasporaOut:
        transfert, taux = service.transferer_depuis_diaspora(
            wallet, data.beneficiaire_tel, data.devise, data.montant_devise, change
        )
        return TransfertDiasporaOut(
            devise=data.devise,
            montant_devise=data.montant_devise,
            taux=taux,
            transfert=TransfertOut.model_validate(transfert),
        )

    return TransfertDiasporaOut.model_validate(
        idem.executer(f"transferts-diaspora:{wallet.id}", cle, data, action)
    )


@router.post("/paiements", status_code=201)
def payer(
    data: PaiementIn,
    wallet: WalletCourant,
    service: Service,
    idem: Idempotence,
    cle: CleIdempotence,
    taches: BackgroundTasks,
    envoyeur: Envoyeur,
) -> TransactionOut:
    def action() -> TransactionOut:
        transaction = service.payer(wallet, data.marchand_id, data.montant)
        webhook = service.repo.webhooks.get(data.marchand_id)
        if webhook is not None:  # R15 : prévenir le marchand, après la réponse
            url, secret = webhook
            evenement = {
                "event_id": f"evt_{uuid.uuid4().hex[:12]}",
                "type": "paiement.recu",
                "montant": str(data.montant),
                "marchand_id": data.marchand_id,
                "client_id": wallet.id,
                "cree_le": datetime.now(UTC).isoformat(),
            }
            taches.add_task(envoyeur.envoyer, url, secret, evenement)
        return TransactionOut.model_validate(transaction)

    return TransactionOut.model_validate(idem.executer(f"paiements:{wallet.id}", cle, data, action))
