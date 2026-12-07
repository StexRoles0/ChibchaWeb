"""Contingencia: RN-36 (algoritmo activo intercambiable) y RN-37 (orden de recuperación)."""

import base64
import hashlib
import hmac
import os

import pytest

from chibchaweb.dominio.errores import ReglaNegocioError, ValidacionError
from chibchaweb.dominio.respaldo import (
    AlgoritmoCifrado,
    ArchivoPlano,
    CifradoAES,
    CifradoCamellia,
    CifradoChaCha20,
    CifradoTwofish,
    GestorContingencia,
    MedioRespaldo,
)

CLAVE = bytes(range(32))
CONTENIDO = '{"tipo": "Usuario", "nombre": "Laura Gómez", "nota": "ñandú €"}'
CLASES = [CifradoAES, CifradoChaCha20, CifradoCamellia, CifradoTwofish]


class MedioEnMemoria(MedioRespaldo):
    def __init__(self, disponible=True):
        self.lineas: list[str] = []
        self._disponible = disponible

    def escribir(self, registro):
        self.lineas.append(registro)

    def leer_pendientes(self):
        return list(self.lineas)

    def disponible(self):
        return self._disponible

    def limpiar(self):
        self.lineas.clear()


@pytest.fixture
def algoritmos():
    return [c(CLAVE) for c in CLASES]


@pytest.fixture
def medio():
    return MedioEnMemoria()


@pytest.fixture
def gestor(algoritmos, medio):
    return GestorContingencia(algoritmos[0], medio)  # AES activo


# --- Estrategias de cifrado --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("clase", "nombre", "minimo"),
    [
        (CifradoAES, "AES", 28),
        (CifradoChaCha20, "ChaCha20", 28),
        (CifradoCamellia, "Camellia", 64),
        (CifradoTwofish, "Twofish", 48),
    ],
)
def test_rn36_ida_y_vuelta_de_cada_algoritmo(clase, nombre, minimo):
    algoritmo = clase(CLAVE)
    assert isinstance(algoritmo, AlgoritmoCifrado) and algoritmo.nombre() == nombre
    cifrado = algoritmo.cifrar(CONTENIDO)
    assert CONTENIDO not in cifrado and len(base64.b64decode(cifrado)) >= minimo
    assert algoritmo.descifrar(cifrado) == CONTENIDO
    assert algoritmo.cifrar(CONTENIDO) != cifrado  # nonce aleatorio
    assert algoritmo.descifrar(algoritmo.cifrar("")) == ""


@pytest.mark.parametrize("clase", CLASES)
def test_rn36_detecta_alteraciones_y_clave_incorrecta(clase):
    algoritmo = clase(CLAVE)
    datos = bytearray(base64.b64decode(algoritmo.cifrar(CONTENIDO)))
    datos[-1] ^= 1
    with pytest.raises(ReglaNegocioError):
        algoritmo.descifrar(base64.b64encode(bytes(datos)).decode())
    with pytest.raises(ReglaNegocioError):
        clase(bytes(32)).descifrar(algoritmo.cifrar(CONTENIDO))
    with pytest.raises(ReglaNegocioError):
        algoritmo.descifrar("no es base64!!")
    with pytest.raises(ReglaNegocioError):
        algoritmo.descifrar(base64.b64encode(b"corto").decode())


def test_rn36_camellia_cuerpo_no_multiplo_de_bloque():
    camellia = CifradoCamellia(CLAVE)
    # tag correcto sobre un cuerpo de longitud inválida: debe fallar por formato, no por padding
    cuerpo = os.urandom(16 + 17)
    tag = hmac.new(camellia._clave_mac, cuerpo, hashlib.sha256).digest()
    with pytest.raises(ReglaNegocioError):
        camellia.descifrar(base64.b64encode(cuerpo + tag).decode())


@pytest.mark.parametrize("clase", CLASES)
def test_rn36_clave_debe_tener_32_bytes(clase):
    with pytest.raises(ValidacionError):
        clase(b"corta")
    with pytest.raises(ValidacionError):
        clase("x" * 32)


def test_algoritmo_cifrado_y_medio_son_interfaces():
    for clase in (AlgoritmoCifrado, MedioRespaldo):
        with pytest.raises(TypeError):
            clase()  # type: ignore[abstract]


# --- Gestor ------------------------------------------------------------------------------------


def test_rn36_respaldar_escribe_la_cabecera_y_el_evento_cifrado(gestor, medio):
    assert gestor.respaldar("Usuario.insertar", CONTENIDO) is True
    assert medio.lineas[0] == "#ALGORITMO AES"
    assert len(medio.lineas) == 2 and CONTENIDO not in medio.lineas[1] and "Usuario" not in medio.lineas[1]
    assert gestor.recuperar_pendientes() == [f"Usuario.insertar|{CONTENIDO}"]


def test_rn36_la_cabecera_se_escribe_una_sola_vez(gestor, medio):
    gestor.respaldar("Usuario.insertar", "a")
    gestor.respaldar("Usuario.actualizar", "b")
    assert [linea.startswith("#") for linea in medio.lineas] == [True, False, False]
    assert gestor.recuperar_pendientes() == ["Usuario.insertar|a", "Usuario.actualizar|b"]


def test_rn36_el_gestor_guarda_solo_el_algoritmo_activo(gestor, algoritmos):
    assert gestor.algoritmo is algoritmos[0]
    assert not hasattr(gestor, "algoritmos") and not hasattr(gestor, "algoritmo_activo")


def test_rn36_cambiar_algoritmo_vuelve_a_cifrar_los_pendientes(gestor, medio, algoritmos):
    gestor.respaldar("Usuario.insertar", CONTENIDO)
    gestor.respaldar("Ticket.actualizar", "otro")
    antes = list(medio.lineas)
    assert gestor.cambiar_algoritmo(algoritmos[1]) is True  # ChaCha20
    assert gestor.algoritmo is algoritmos[1] and medio.lineas[0] == "#ALGORITMO ChaCha20"
    assert medio.lineas[1:] != antes[1:] and len(medio.lineas) == 3
    # el medio solo se descifra ya con el nuevo algoritmo
    assert algoritmos[1].descifrar(medio.lineas[1]) == f"Usuario.insertar|{CONTENIDO}"
    with pytest.raises(ReglaNegocioError):
        algoritmos[0].descifrar(medio.lineas[1])
    assert gestor.recuperar_pendientes() == [f"Usuario.insertar|{CONTENIDO}", "Ticket.actualizar|otro"]


def test_rn36_recorre_los_cuatro_algoritmos_sin_perder_pendientes(gestor, algoritmos):
    gestor.respaldar("Evento.uno", "1")
    for nuevo in (*algoritmos[1:], algoritmos[0]):
        assert gestor.cambiar_algoritmo(nuevo) is True
        gestor.respaldar(f"Evento.{nuevo.nombre()}", nuevo.nombre())
    assert gestor.recuperar_pendientes() == [
        "Evento.uno|1",
        "Evento.ChaCha20|ChaCha20",
        "Evento.Camellia|Camellia",
        "Evento.Twofish|Twofish",
        "Evento.AES|AES",
    ]


def test_rn36_cambiar_algoritmo_sin_pendientes_no_escribe_nada(gestor, medio, algoritmos):
    assert gestor.cambiar_algoritmo(algoritmos[3]) is True
    assert medio.lineas == [] and gestor.algoritmo is algoritmos[3]
    gestor.respaldar("Usuario.insertar", "x")
    assert medio.lineas[0] == "#ALGORITMO Twofish"


def test_rn36_cambiar_algoritmo_devuelve_false_si_falla_y_no_toca_el_medio(gestor, medio, algoritmos):
    gestor.respaldar("Usuario.insertar", "x")
    antes = list(medio.lineas)
    medio.lineas[1] = "no-es-base64-valido"
    corrupto = list(medio.lineas)
    assert gestor.cambiar_algoritmo(algoritmos[1]) is False
    assert gestor.algoritmo is algoritmos[0] and medio.lineas == corrupto != antes
    assert gestor.cambiar_algoritmo(None) is False  # type: ignore[arg-type]


def test_rn36_si_la_reescritura_falla_a_medias_restaura_las_lineas_originales(algoritmos):
    class MedioQueFallaAlTercero(MedioEnMemoria):
        def escribir(self, registro):
            if getattr(self, "fallar", False) and len(self.lineas) == 2:
                self.fallar = False  # falla una sola vez: la restauración posterior sí puede escribir
                raise OSError("disco lleno")
            super().escribir(registro)

    medio = MedioQueFallaAlTercero()
    gestor = GestorContingencia(algoritmos[0], medio)
    for i in range(3):
        gestor.respaldar("Comision.insertar", f"#{i}")
    antes = list(medio.lineas)
    medio.fallar = True
    assert gestor.cambiar_algoritmo(algoritmos[1]) is False
    assert medio.lineas == antes and gestor.algoritmo is algoritmos[0]
    assert len(gestor.recuperar_pendientes()) == 3


def test_rn36_respaldar_devuelve_false_si_el_medio_quedo_cifrado_con_otro_algoritmo(gestor, medio, algoritmos):
    gestor.respaldar("Usuario.insertar", "x")
    reiniciado = GestorContingencia(algoritmos[2], medio)  # p. ej. tras un reinicio con otro algoritmo por defecto
    assert reiniciado.respaldar("Usuario.insertar", "y") is False
    assert len(medio.lineas) == 2
    with pytest.raises(ReglaNegocioError, match="AES"):
        reiniciado.recuperar_pendientes()


def test_rn37_recupera_en_el_orden_escrito_y_confirmar_vacia(gestor, medio):
    for i in range(5):
        gestor.respaldar("Comision.insertar", f"#{i}")
    assert [p.split("|", 1)[1] for p in gestor.recuperar_pendientes()] == [f"#{i}" for i in range(5)]
    assert len(medio.lineas) == 6  # cabecera + 5 eventos; recuperar no vacía el medio
    assert gestor.confirmar_sincronizacion() is True
    assert gestor.recuperar_pendientes() == []
    assert medio.lineas == []


def test_d26_confirmar_conserva_los_eventos_que_llegaron_despues(gestor, medio, algoritmos):
    gestor.respaldar("Comision.insertar", "uno")
    gestor.respaldar("Comision.insertar", "dos")
    assert len(gestor.recuperar_pendientes()) == 2  # lo que se sincroniza
    gestor.respaldar("Comision.insertar", "tres")  # llega durante la sincronización
    assert gestor.cambiar_algoritmo(algoritmos[1]) is True  # y el algoritmo rota en medio
    assert gestor.confirmar_sincronizacion() is True
    assert medio.lineas[0] == "#ALGORITMO ChaCha20"
    assert gestor.recuperar_pendientes() == ["Comision.insertar|tres"]
    assert gestor.confirmar_sincronizacion() is True
    assert medio.lineas == []


def test_rn36_registro_de_respaldo_alterado_o_con_otra_clave(gestor, medio, algoritmos):
    gestor.respaldar("Usuario.insertar", CONTENIDO)
    medio.lineas[1] = algoritmos[1].cifrar("Usuario.insertar|x")  # cifrado con otro algoritmo
    with pytest.raises(ReglaNegocioError):
        gestor.recuperar_pendientes()


def test_gestor_validaciones(algoritmos, medio, gestor):
    with pytest.raises(ValidacionError):
        GestorContingencia(None, medio)  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        GestorContingencia(algoritmos[0], None)  # type: ignore[arg-type]
    for tipo in ("", "A|B"):
        with pytest.raises(ValidacionError):
            gestor.respaldar(tipo, "x")
    assert gestor.medio is medio


def test_respaldar_devuelve_false_con_medio_no_disponible(algoritmos):
    gestor = GestorContingencia(algoritmos[0], MedioEnMemoria(disponible=False))
    assert gestor.respaldar("Usuario.insertar", "x") is False


def test_confirmar_sincronizacion_devuelve_false_si_el_medio_falla(algoritmos):
    class MedioQueNoLimpia(MedioEnMemoria):
        def limpiar(self):
            raise OSError("solo lectura")

    gestor = GestorContingencia(algoritmos[0], MedioQueNoLimpia())
    assert gestor.confirmar_sincronizacion() is False


def test_codigo_seguridad_no_se_respalda_si_el_mapeador_no_lo_incluye(gestor, medio):
    # El gestor solo escribe lo que recibe y cifrado: nunca texto en claro.
    gestor.respaldar("Usuario.insertar", '{"numero": "4242424242424242"}')
    assert all("4242424242424242" not in linea for linea in medio.lineas)


# --- ArchivoPlano ------------------------------------------------------------------------------


def test_archivo_plano_escribe_lee_y_limpia(tmp_path):
    archivo = ArchivoPlano(str(tmp_path / "sub" / "respaldo.txt"))
    assert archivo.ruta.endswith("respaldo.txt")
    assert archivo.disponible() and archivo.leer_pendientes() == []
    archivo.escribir("abc")
    archivo.escribir("def")
    assert archivo.disponible()
    assert archivo.leer_pendientes() == ["abc", "def"]
    archivo.limpiar()
    assert archivo.leer_pendientes() == []
    ArchivoPlano(str(tmp_path / "no-existe.txt")).limpiar()


def test_archivo_plano_validaciones(tmp_path):
    with pytest.raises(ValidacionError):
        ArchivoPlano("  ")
    with pytest.raises(ValidacionError):
        ArchivoPlano(str(tmp_path / "r.txt")).escribir("a\nb")
    directorio = tmp_path / "es-directorio"
    directorio.mkdir()
    assert ArchivoPlano(str(directorio)).disponible() is False


def test_gestor_con_archivo_plano_de_punta_a_punta(tmp_path, algoritmos):
    gestor = GestorContingencia(algoritmos[3], ArchivoPlano(str(tmp_path / "respaldo.txt")))  # Twofish
    gestor.respaldar("SolicitudDominio.insertar", CONTENIDO)
    assert gestor.cambiar_algoritmo(algoritmos[2]) is True  # Camellia
    gestor.respaldar("Suscripcion.actualizar", "otro")
    assert gestor.recuperar_pendientes() == [f"SolicitudDominio.insertar|{CONTENIDO}", "Suscripcion.actualizar|otro"]
    nuevo = GestorContingencia(algoritmos[2], ArchivoPlano(str(tmp_path / "respaldo.txt")))  # otro proceso
    assert nuevo.recuperar_pendientes() == gestor.recuperar_pendientes()


def test_archivo_plano_se_crea_con_permisos_0600(tmp_path):
    ruta = tmp_path / "sub" / "respaldo.log"
    ArchivoPlano(str(ruta)).escribir("linea")
    assert (ruta.stat().st_mode & 0o777) == 0o600
