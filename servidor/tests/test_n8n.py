import json
from pathlib import Path


FLUJO = Path(__file__).resolve().parents[1] / "n8n" / "tutoria_revision.json"


def test_flujo_revision_tiene_validacion_reintentos_y_trazabilidad():
    flujo = json.loads(FLUJO.read_text(encoding="utf-8"))
    nombres = {nodo["name"] for nodo in flujo["nodes"]}
    tipos = {nodo["type"] for nodo in flujo["nodes"]}
    codigo = "\n".join(
        nodo["parameters"].get("jsCode", "")
        for nodo in flujo["nodes"]
        if nodo["type"] == "n8n-nodes-base.code"
    )

    assert "n8n-nodes-base.scheduleTrigger" in tipos
    assert "Validar respuesta de FastAPI" in nombres
    assert "Consultar cola persistida" in nombres
    assert "ejecucion_id" in codigo
    assert "retryOnFail" in json.dumps(flujo)
