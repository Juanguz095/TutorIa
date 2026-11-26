"""Validación de alertas y controles de herramientas para TutorIA."""

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from agente_evidencia import preparar_evidencia
from modelo import VARIABLES, priorizar_casos


class HarnessValidationError(ValueError):
    """Error estable que permite a FastAPI y n8n clasificar una falla."""

    def __init__(self, code, field=None, detail=None):
        self.code = code
        self.field = field
        self.detail = detail
        super().__init__(detail or code)


def _numero_valido(valor, campo):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise HarnessValidationError(
            "INVALID_ACADEMIC_VALUE", campo, f"El campo {campo} debe ser numérico"
        )
    if not math.isfinite(valor) or valor < 0:
        raise HarnessValidationError(
            "INVALID_ACADEMIC_VALUE", campo, f"El campo {campo} contiene un valor inválido"
        )


def validar_filas(filas: Iterable[Mapping]):
    registros = {}
    for fila in filas:
        if "id" not in fila or not isinstance(fila["id"], str) or not fila["id"].strip():
            raise HarnessValidationError(
                "INVALID_STUDENT_ID", "id", "El identificador interno no puede estar vacío"
            )
        alumno = fila["id"].strip()
        periodo = fila.get("semestre")
        if isinstance(periodo, bool) or not isinstance(periodo, int) or periodo < 0:
            raise HarnessValidationError(
                "INVALID_PERIOD", "semestre", "El semestre debe ser un entero no negativo"
            )
        clave = alumno, periodo
        if clave in registros:
            raise HarnessValidationError(
                "DUPLICATE_STUDENT_PERIOD",
                "id",
                "La combinación de estudiante y semestre está duplicada",
            )
        for campo in VARIABLES:
            if campo not in fila:
                raise HarnessValidationError(
                    "MISSING_ACADEMIC_VALUE", campo, f"Falta el campo {campo}"
                )
            valor = fila[campo]
            _numero_valido(valor, campo)
            if campo == "promedio_previo" and valor > 20:
                raise HarnessValidationError(
                    "INVALID_ACADEMIC_VALUE",
                    campo,
                    "El promedio debe estar en la escala de 0 a 20",
                )
        filas_normalizadas = dict(fila)
        filas_normalizadas["id"] = alumno
        registros[clave] = filas_normalizadas
    if not registros:
        raise HarnessValidationError(
            "EMPTY_DATASET", "filas", "No existen filas académicas para evaluar"
        )
    return registros


def validar_caso(caso: Mapping, fila: Mapping):
    for campo in ("id", "semestre", "riesgo_estimado", "senales"):
        if campo not in caso:
            raise HarnessValidationError(
                "MISSING_CASE_FIELD", campo, f"Falta el campo {campo} en el caso"
            )

    if caso["id"] != fila["id"]:
        raise HarnessValidationError(
            "CASE_ROW_MISMATCH", "id", "El caso no corresponde al registro académico"
        )
    if caso["semestre"] != fila["semestre"]:
        raise HarnessValidationError(
            "CASE_ROW_MISMATCH", "semestre", "El periodo del caso no coincide con el registro"
        )

    riesgo = caso["riesgo_estimado"]
    if (
        isinstance(riesgo, bool)
        or not isinstance(riesgo, (int, float))
        or not math.isfinite(riesgo)
        or not 0 <= riesgo <= 1
    ):
        raise HarnessValidationError(
            "INVALID_RISK", "riesgo_estimado", "El riesgo debe estar entre 0 y 1"
        )

    senales = caso["senales"]
    if not isinstance(senales, list) or not 1 <= len(senales) <= 2:
        raise HarnessValidationError(
            "INVALID_SIGNALS", "senales", "Debe haber una o dos señales verificables"
        )
    variables_vistas = set()
    for senal in senales:
        if not isinstance(senal, dict):
            raise HarnessValidationError(
                "INVALID_SIGNAL", "senales", "Cada señal debe ser un objeto"
            )
        variable = senal.get("variable")
        if variable not in VARIABLES:
            raise HarnessValidationError(
                "INVALID_SIGNAL", "senales", "La señal no pertenece al esquema del modelo"
            )
        if variable in variables_vistas:
            raise HarnessValidationError(
                "DUPLICATE_SIGNAL", "senales", "No se permiten señales repetidas"
            )
        variables_vistas.add(variable)
        if senal.get("valor") != fila[variable]:
            raise HarnessValidationError(
                "SIGNAL_ROW_MISMATCH", variable, "El valor de la señal no coincide con la fila"
            )
        aporte = senal.get("aporte_log_odds")
        if isinstance(aporte, bool) or not isinstance(aporte, (int, float)):
            raise HarnessValidationError(
                "INVALID_SIGNAL_CONTRIBUTION",
                "aporte_log_odds",
                "El aporte log-odds debe ser numérico",
            )
        if not math.isfinite(senal["aporte_log_odds"]):
            raise HarnessValidationError(
                "INVALID_SIGNAL_CONTRIBUTION",
                "aporte_log_odds",
                "El aporte log-odds debe ser finito",
            )


def procesar_casos(modelo, filas, origen_datos="sintetico", version_modelo="1.0.0"):
    registros = validar_filas(filas)
    filas_normalizadas = list(registros.values())
    casos = priorizar_casos(modelo, filas_normalizadas)
    for caso in casos:
        fila = registros[caso["id"], caso["semestre"]]
        validar_caso(caso, fila)
        caso["evidencia"] = {
            **preparar_evidencia(caso, fila),
            "revision_normativa": "pendiente_de_revision_humana",
            "decision": "REQUIRES_HUMAN_APPROVAL",
            "motivo_decision": "Toda alerta requiere revisión antes de contactar al estudiante",
            "contacto_autorizado": False,
        }
        caso["trazabilidad"] = {
            "origen_datos": origen_datos,
            "modelo": "logistic-regression",
            "version_modelo": version_modelo,
            "harness": "validado",
        }
    return casos


LIMITE_MAXIMO_LLAMADAS = 10


class ErrorHarnessAgente(RuntimeError):
    """Falla de autorización o ejecución identificable por código."""

    def __init__(self, codigo: str):
        self.codigo = codigo
        super().__init__(codigo)


@dataclass(frozen=True)
class RegistroHerramienta:
    herramienta: str
    estado: Literal["correcto", "fallido"]
    codigo_error: str | None = None


class ContextoArchivosAgente:
    """Acceso a archivos limitado a raíces configuradas para lectura y escritura."""

    def __init__(
        self,
        carpetas_lectura: Iterable[str | Path] = (),
        carpetas_escritura: Iterable[str | Path] = (),
    ):
        self._carpetas_lectura = self._validar_carpetas(carpetas_lectura)
        self._carpetas_escritura = self._validar_carpetas(carpetas_escritura)

    @staticmethod
    def _validar_carpetas(carpetas: Iterable[str | Path]) -> tuple[Path, ...]:
        raices = []
        for carpeta in carpetas:
            ruta = Path(carpeta).expanduser().resolve(strict=True)
            if not ruta.is_dir():
                raise ValueError(f"La raíz autorizada no es una carpeta: {ruta}")
            raices.append(ruta)
        return tuple(raices)

    @staticmethod
    def _ruta_dentro_de_raices(
        ruta: str | Path, raices: tuple[Path, ...]
    ) -> Path:
        destino = Path(ruta).expanduser().resolve()
        if not any(destino == raiz or raiz in destino.parents for raiz in raices):
            raise ErrorHarnessAgente("CARPETA_NO_AUTORIZADA")
        return destino

    def leer_texto(self, ruta: str | Path) -> str:
        destino = self._ruta_dentro_de_raices(ruta, self._carpetas_lectura)
        return destino.read_text(encoding="utf-8")

    def escribir_texto(self, ruta: str | Path, contenido: str) -> None:
        destino = self._ruta_dentro_de_raices(ruta, self._carpetas_escritura)
        destino.write_text(contenido, encoding="utf-8")


Herramienta = Callable[..., Any]


class HarnessAgente:
    """Ejecuta herramientas permitidas y registra cada intento del agente.

    Las herramientas registradas son código de confianza. Las restricciones
    de archivos aplican cuando usan ``ContextoArchivosAgente``; no son un
    aislamiento del sistema operativo para código Python arbitrario.
    """

    def __init__(
        self,
        herramientas: Mapping[str, Herramienta],
        herramientas_permitidas: Iterable[str],
        carpetas_lectura: Iterable[str | Path] = (),
        carpetas_escritura: Iterable[str | Path] = (),
        max_llamadas: int = 10,
    ):
        if (
            isinstance(max_llamadas, bool)
            or not isinstance(max_llamadas, int)
            or not 1 <= max_llamadas <= LIMITE_MAXIMO_LLAMADAS
        ):
            raise ValueError(
                f"max_llamadas debe ser un entero entre 1 y {LIMITE_MAXIMO_LLAMADAS}"
            )
        self._herramientas = dict(herramientas)
        self._herramientas_permitidas = frozenset(herramientas_permitidas)
        self._max_llamadas = max_llamadas
        self._llamadas = 0
        self._registro: list[RegistroHerramienta] = []
        self.contexto = ContextoArchivosAgente(
            carpetas_lectura=carpetas_lectura,
            carpetas_escritura=carpetas_escritura,
        )

    @property
    def registro(self) -> tuple[RegistroHerramienta, ...]:
        return tuple(self._registro)

    def _registrar(
        self, herramienta: str, estado: Literal["correcto", "fallido"], codigo_error=None
    ) -> None:
        self._registro.append(RegistroHerramienta(herramienta, estado, codigo_error))

    def ejecutar(self, nombre: str, *args, **kwargs) -> Any:
        if self._llamadas >= self._max_llamadas:
            self._registrar(nombre, "fallido", "LIMITE_DE_LLAMADAS")
            raise ErrorHarnessAgente("LIMITE_DE_LLAMADAS")
        self._llamadas += 1

        if nombre not in self._herramientas_permitidas:
            self._registrar(nombre, "fallido", "HERRAMIENTA_NO_AUTORIZADA")
            raise ErrorHarnessAgente("HERRAMIENTA_NO_AUTORIZADA")
        if nombre not in self._herramientas:
            self._registrar(nombre, "fallido", "HERRAMIENTA_NO_REGISTRADA")
            raise ErrorHarnessAgente("HERRAMIENTA_NO_REGISTRADA")

        try:
            resultado = self._herramientas[nombre](self.contexto, *args, **kwargs)
        except ErrorHarnessAgente as error:
            self._registrar(nombre, "fallido", error.codigo)
            raise
        except Exception:
            self._registrar(nombre, "fallido", "ERROR_DE_HERRAMIENTA")
            raise

        self._registrar(nombre, "correcto")
        return resultado
