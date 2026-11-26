import math

import pytest
from fastapi.testclient import TestClient

from harness import HarnessValidationError, procesar_casos, validar_caso
import api


def fila_valida(alumno="EST-001", semestre=13):
    return {
        "id": alumno,
        "semestre": semestre,
        "promedio_previo": 12.5,
        "creditos_aprobados_previos": 36,
        "cursos_repetidos": 1,
        "carga_actual": 18,
    }


def test_rechaza_valores_academicos_invalidos():
    fila = fila_valida()
    fila["promedio_previo"] = math.nan

    with pytest.raises(HarnessValidationError) as error:
        procesar_casos(None, [fila])

    assert error.value.code == "INVALID_ACADEMIC_VALUE"
    assert error.value.field == "promedio_previo"


def test_rechaza_identificadores_vacios():
    fila = fila_valida(alumno=" ")

    with pytest.raises(HarnessValidationError) as error:
        procesar_casos(None, [fila])

    assert error.value.code == "INVALID_STUDENT_ID"


def test_rechaza_filas_duplicadas():
    fila = fila_valida()

    with pytest.raises(HarnessValidationError) as error:
        procesar_casos(None, [fila, dict(fila)])

    assert error.value.code == "DUPLICATE_STUDENT_PERIOD"


def test_rechaza_senales_fuera_del_esquema():
    fila = fila_valida()
    caso = {
        "id": fila["id"],
        "semestre": fila["semestre"],
        "riesgo_estimado": 0.7,
        "senales": [{"variable": "dato_secreto", "valor": "x", "aporte_log_odds": 1.0}],
    }

    with pytest.raises(HarnessValidationError) as error:
        validar_caso(caso, fila)

    assert error.value.code == "INVALID_SIGNAL"


def test_rechaza_aporte_log_odds_booleano():
    fila = fila_valida()
    caso = {
        "id": fila["id"],
        "semestre": fila["semestre"],
        "riesgo_estimado": 0.7,
        "senales": [{
            "variable": "promedio_previo",
            "valor": fila["promedio_previo"],
            "aporte_log_odds": True,
        }],
    }

    with pytest.raises(HarnessValidationError) as error:
        validar_caso(caso, fila)

    assert error.value.code == "INVALID_SIGNAL_CONTRIBUTION"


def test_api_expone_trazabilidad_y_gating_humano():
    with TestClient(api.app) as client:
        salud = client.get("/health")
        casos = client.post("/events", json={"semestre": 13})

    assert salud.status_code == 200
    assert salud.json()["harness"] == "v2"
    assert casos.status_code == 200
    payload = casos.json()
    assert payload["casos"]
    caso = payload["casos"][0]
    assert caso["evidencia"]["decision"] == "REQUIRES_HUMAN_APPROVAL"
    assert caso["evidencia"]["contacto_autorizado"] is False
    assert caso["trazabilidad"]["harness"] == "validado"
