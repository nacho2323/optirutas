from collections import OrderedDict
from threading import Lock
from time import monotonic, sleep


class Intervalo:
    """Una solicitud en vuelo y una pausa mínima incluso después de un error."""

    def __init__(self, segundos: float):
        self.segundos = segundos
        self._lock = Lock()
        self._siguiente = 0.0

    def __enter__(self):
        if not self._lock.acquire(timeout=3):
            raise TimeoutError("Servicio de mapas ocupado. Reintentá en unos segundos.")
        try:
            espera = self._siguiente - monotonic()
            if espera > 0:
                sleep(espera)
        except BaseException:
            self._lock.release()
            raise

    def __exit__(self, *args):
        self._siguiente = monotonic() + self.segundos
        self._lock.release()


class LimiteVentana:
    def __init__(self, maximo: int, segundos: int):
        self.maximo = maximo
        self.segundos = segundos
        self._registros = OrderedDict()
        self._lock = Lock()

    def permitir(self, clave):
        ventana = int(monotonic() // self.segundos)
        with self._lock:
            anterior, usos = self._registros.pop(clave, (ventana, 0))
            if anterior != ventana:
                usos = 0
            self._registros[clave] = (ventana, usos + 1)
            if len(self._registros) > 2048:
                self._registros.popitem(last=False)
            return usos < self.maximo
