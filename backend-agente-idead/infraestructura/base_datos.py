"""Gestor de conexiones y sesiones hacia la base de datos PostgreSQL."""

import os
from contextlib import contextmanager
from typing import Iterator

import psycopg2
from dotenv import load_dotenv
from psycopg2.extensions import connection as PsycopgConnection
from psycopg2.pool import ThreadedConnectionPool


class GestorBaseDatos:
    def __init__(self, minconn: int = 1, maxconn: int = 10) -> None:
        load_dotenv()
        database_url = os.getenv("DATABASE_URL")
        opciones_red = {
            "connect_timeout": 10,
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 5,
        }

        if database_url:
            self._pool = ThreadedConnectionPool(
                minconn,
                maxconn,
                dsn=database_url,
                **opciones_red,
            )
            return

        db_password = os.getenv("POSTGRES_PASSWORD")
        if not db_password:
            raise RuntimeError(
                "Debes configurar DATABASE_URL o POSTGRES_PASSWORD en el archivo .env."
            )

        parametros: dict[str, object] = {
            "host": os.getenv("POSTGRES_HOST", "localhost"),
            "port": int(os.getenv("POSTGRES_PORT", "5432")),
            "dbname": os.getenv("POSTGRES_DB", "agente_idead_db"),
            "user": os.getenv("POSTGRES_USER", "idead_admin"),
            "password": db_password,
            **opciones_red,
        }
        sslmode = os.getenv("POSTGRES_SSLMODE")
        if sslmode:
            parametros["sslmode"] = sslmode

        self._pool = ThreadedConnectionPool(minconn, maxconn, **parametros)

    def _conexion_activa(self, conexion: PsycopgConnection) -> bool:
        estado_cerrado = getattr(conexion, "closed", 0)
        if isinstance(estado_cerrado, int) and estado_cerrado != 0:
            return False
        if not hasattr(conexion, "cursor"):
            return True
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute("SELECT 1")
            if getattr(conexion, "autocommit", False) is False:
                conexion.commit()
            return True
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            return False
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except psycopg2.Error:
                    pass

    def _obtener_conexion_viva(self) -> PsycopgConnection:
        max_intentos = getattr(self._pool, "maxconn", 2)
        intentos = max_intentos if isinstance(max_intentos, int) and max_intentos > 0 else 2
        for _ in range(intentos):
            conexion = self._pool.getconn()
            if self._conexion_activa(conexion):
                return conexion
            self._pool.putconn(conexion, close=True)
        return self._pool.getconn()

    @contextmanager
    def obtener_conexion(self) -> Iterator[PsycopgConnection]:
        conexion = self._obtener_conexion_viva()
        conexion_rota = False
        try:
            yield conexion
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            conexion_rota = True
            estado_cerrado = getattr(conexion, "closed", 0)
            if not (isinstance(estado_cerrado, int) and estado_cerrado != 0):
                try:
                    conexion.rollback()
                except psycopg2.Error:
                    pass
            raise
        except Exception:
            conexion.rollback()
            raise
        finally:
            if conexion_rota:
                self._pool.putconn(conexion, close=True)
            else:
                self._pool.putconn(conexion)

    def cerrar_pool(self) -> None:
        self._pool.closeall()