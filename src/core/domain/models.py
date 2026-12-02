"""
Fachada de exportação dos contratos Pydantic de Tabelas Fato (`src.core.domain.models`).

Cada payload possui seu módulo dedicado segundo a regra "1 Classe Principal por Arquivo":
- `FocoFatoPayload` em `src/core/domain/fire_focus_payload.py`
- `EventoFatoPayload` em `src/core/domain/fire_event_payload.py`
"""
from src.core.domain.fire_event_payload import EventoFatoPayload
from src.core.domain.fire_focus_payload import FocoFatoPayload

__all__ = ["EventoFatoPayload", "FocoFatoPayload"]
