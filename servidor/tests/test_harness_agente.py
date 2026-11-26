import pytest

import harness
from harness import ErrorHarnessAgente, HarnessAgente


def test_agent_tool_controls_live_in_main_harness_module():
    assert hasattr(harness, "HarnessAgente")
    assert hasattr(harness, "ErrorHarnessAgente")


def test_solo_ejecuta_herramientas_autorizadas_y_registra_estado():
    ejecutadas = []
    harness = HarnessAgente(
        herramientas={
            "permitida": lambda contexto: ejecutadas.append("permitida") or "ok",
            "bloqueada": lambda contexto: ejecutadas.append("bloqueada") or "no",
        },
        herramientas_permitidas={"permitida"},
    )

    assert harness.ejecutar("permitida") == "ok"
    with pytest.raises(ErrorHarnessAgente) as error:
        harness.ejecutar("bloqueada")

    assert error.value.codigo == "HERRAMIENTA_NO_AUTORIZADA"
    assert ejecutadas == ["permitida"]
    assert [(r.herramienta, r.estado) for r in harness.registro] == [
        ("permitida", "correcto"),
        ("bloqueada", "fallido"),
    ]


def test_no_permite_leer_fuera_de_las_carpetas_autorizadas(tmp_path):
    permitida = tmp_path / "lectura"
    permitida.mkdir()
    secreta = tmp_path / "secreto.txt"
    secreta.write_text("privado", encoding="utf-8")
    harness = HarnessAgente(
        herramientas={"leer": lambda contexto, ruta: contexto.leer_texto(ruta)},
        herramientas_permitidas={"leer"},
        carpetas_lectura=[permitida],
    )

    with pytest.raises(ErrorHarnessAgente) as error:
        harness.ejecutar("leer", secreta)

    assert error.value.codigo == "CARPETA_NO_AUTORIZADA"
    assert harness.registro[-1].estado == "fallido"


def test_no_permite_escribir_fuera_de_las_carpetas_autorizadas(tmp_path):
    permitida = tmp_path / "escritura"
    permitida.mkdir()
    destino = tmp_path / "fuera" / "resultado.txt"
    harness = HarnessAgente(
        herramientas={
            "escribir": lambda contexto, ruta: contexto.escribir_texto(ruta, "dato")
        },
        herramientas_permitidas={"escribir"},
        carpetas_escritura=[permitida],
    )

    with pytest.raises(ErrorHarnessAgente) as error:
        harness.ejecutar("escribir", destino)

    assert error.value.codigo == "CARPETA_NO_AUTORIZADA"
    assert not destino.exists()
    assert harness.registro[-1].estado == "fallido"


def test_limita_a_diez_llamadas_y_rechaza_la_siguiente():
    llamadas = []
    harness = HarnessAgente(
        herramientas={"consultar": lambda contexto: llamadas.append(True) or "ok"},
        herramientas_permitidas={"consultar"},
    )

    for _ in range(10):
        assert harness.ejecutar("consultar") == "ok"

    with pytest.raises(ErrorHarnessAgente) as error:
        harness.ejecutar("consultar")

    assert error.value.codigo == "LIMITE_DE_LLAMADAS"
    assert len(llamadas) == 10
    assert harness.registro[-1].estado == "fallido"


def test_no_permite_configurar_un_limite_mayor_a_diez():
    with pytest.raises(ValueError):
        HarnessAgente(
            herramientas={},
            herramientas_permitidas=set(),
            max_llamadas=11,
        )


def test_registra_fallo_de_herramienta_y_propaga_el_error():
    def falla(contexto):
        raise RuntimeError("error de herramienta")

    harness = HarnessAgente(
        herramientas={"fallida": falla},
        herramientas_permitidas={"fallida"},
    )

    with pytest.raises(RuntimeError, match="error de herramienta"):
        harness.ejecutar("fallida")

    assert harness.registro[-1].herramienta == "fallida"
    assert harness.registro[-1].estado == "fallido"
    assert harness.registro[-1].codigo_error == "ERROR_DE_HERRAMIENTA"


def test_permite_archivos_dentro_de_sus_carpetas_separadas(tmp_path):
    lectura = tmp_path / "lectura"
    escritura = tmp_path / "escritura"
    lectura.mkdir()
    escritura.mkdir()
    origen = lectura / "entrada.txt"
    origen.write_text("entrada", encoding="utf-8")
    destino = escritura / "salida.txt"
    harness = HarnessAgente(
        herramientas={
            "copiar": lambda contexto, src, dst: contexto.escribir_texto(
                dst, contexto.leer_texto(src)
            )
        },
        herramientas_permitidas={"copiar"},
        carpetas_lectura=[lectura],
        carpetas_escritura=[escritura],
    )

    harness.ejecutar("copiar", origen, destino)

    assert destino.read_text(encoding="utf-8") == "entrada"
    assert harness.registro[-1].estado == "correcto"
