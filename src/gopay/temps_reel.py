"""Partie C : les agents en WebSocket (R14)."""

from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["Temps réel"])


class GestionnaireAgents:
    """Garde les connexions WebSocket ouvertes des agents."""

    def __init__(self) -> None:
        self.connexions: dict[int, set[WebSocket]] = {}

    async def connecter(self, agent_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self.connexions.setdefault(agent_id, set()).add(ws)

    def deconnecter(self, agent_id: int, ws: WebSocket) -> None:
        self.connexions.get(agent_id, set()).discard(ws)

    async def diffuser(self, message: dict[str, Any]) -> None:
        """Envoie le message à tous les agents connectés."""
        for connexions in list(self.connexions.values()):
            for ws in list(connexions):
                await ws.send_json(message)


agents = GestionnaireAgents()


@router.websocket("/ws/agents/{agent_id}")
async def canal_agent(ws: WebSocket, agent_id: int) -> None:
    await agents.connecter(agent_id, ws)
    try:
        while True:
            message = await ws.receive_json()  # l'agent peut répondre : accusé de réception
            await ws.send_json({"type": "accuse", "recu": message})
    except WebSocketDisconnect:
        agents.deconnecter(agent_id, ws)
