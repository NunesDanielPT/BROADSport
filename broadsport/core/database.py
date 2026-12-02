"""Base de dados por desporto (SQLite) com exportar/importar.

Cada desporto tem o seu ficheiro .sqlite em %APPDATA%\\BROADSport\\bases-de-dados.
As subclasses definem SCHEMA (SQL) e TABLES (as tabelas a exportar).

Exportar  -> um ficheiro .json com todas as tabelas (fácil de ler/editar/partilhar)
            ou um .csv por tabela, ou uma cópia do .sqlite.
Importar  -> lê o .json; linhas com a mesma chave única são atualizadas,
            as novas são acrescentadas (nada é apagado).
"""

from __future__ import annotations

import csv
import json
import shutil
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .paths import databases_dir

FORMAT_VERSION = 1


class SportDatabase:
    SPORT_ID = "generic"
    SCHEMA = ""                      # CREATE TABLE ... (subclasses)
    # tabela -> coluna(s) que identificam um registo ao importar (para fundir sem duplicar)
    TABLES: dict[str, tuple[str, ...]] = {}

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else databases_dir() / f"{self.SPORT_ID}.sqlite"
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        with self._lock:
            self.conn.executescript(self.SCHEMA)
            self.migrate()
            self.conn.commit()

    # -- utilitários ---------------------------------------------------------
    def migrate(self) -> None:
        """Sobrescrever para acrescentar colunas em versões novas (ALTER TABLE ...)."""

    def add_column_if_missing(self, table: str, column: str, decl: str) -> None:
        cols = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")

    def query(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, tuple(params))]

    def execute(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self._lock:
            cur = self.conn.execute(sql, tuple(params))
            self.conn.commit()
            return cur.lastrowid

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    # -- exportar ------------------------------------------------------------
    def export_json(self, target: Path | str) -> Path:
        target = Path(target)
        payload = {
            "broadsport": FORMAT_VERSION,
            "sport": self.SPORT_ID,
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "tables": {t: self.query(f"SELECT * FROM {t}") for t in self.TABLES},
        }
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return target

    def export_csv(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        out = []
        for table in self.TABLES:
            rows = self.query(f"SELECT * FROM {table}")
            path = folder / f"{self.SPORT_ID}_{table}.csv"
            cols = [r["name"] for r in self.query(f"PRAGMA table_info({table})")]
            with path.open("w", newline="", encoding="utf-8-sig") as fh:  # utf-8-sig: abre bem no Excel
                w = csv.DictWriter(fh, fieldnames=cols, delimiter=";")
                w.writeheader()
                w.writerows(rows)
            out.append(path)
        return out

    def backup_sqlite(self, target: Path | str) -> Path:
        target = Path(target)
        with self._lock:
            dst = sqlite3.connect(str(target))
            self.conn.backup(dst)
            dst.close()
        return target

    # -- importar ------------------------------------------------------------
    def import_json(self, source: Path | str) -> dict[str, int]:
        data = json.loads(Path(source).read_text(encoding="utf-8"))
        if data.get("sport") not in (self.SPORT_ID, None):
            raise ValueError(f"Este ficheiro é do desporto '{data.get('sport')}', não de '{self.SPORT_ID}'.")
        counts: dict[str, int] = {}
        with self._lock:
            for table, keys in self.TABLES.items():
                rows = data.get("tables", {}).get(table, [])
                counts[table] = self._merge_rows(table, keys, rows)
            self.conn.commit()
        return counts

    def import_csv(self, table: str, source: Path | str) -> int:
        with Path(source).open(encoding="utf-8-sig", newline="") as fh:
            sample = fh.read(2048)
            fh.seek(0)
            delim = ";" if sample.count(";") >= sample.count(",") else ","
            rows = list(csv.DictReader(fh, delimiter=delim))
        with self._lock:
            n = self._merge_rows(table, self.TABLES[table], rows)
            self.conn.commit()
        return n

    def _merge_rows(self, table: str, keys: tuple[str, ...], rows: list[dict]) -> int:
        cols = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})")}
        n = 0
        for row in rows:
            row = {k: (None if v == "" else v) for k, v in row.items() if k in cols and k != "id"}
            if not row:
                continue
            existing = None
            if keys and all(row.get(k) not in (None, "") for k in keys):
                where = " AND ".join(f"{k} = ?" for k in keys)
                existing = self.conn.execute(
                    f"SELECT id FROM {table} WHERE {where}", [row[k] for k in keys]
                ).fetchone()
            if existing:
                sets = ", ".join(f"{k} = ?" for k in row)
                self.conn.execute(f"UPDATE {table} SET {sets} WHERE id = ?", [*row.values(), existing["id"]])
            else:
                names = ", ".join(row)
                marks = ", ".join("?" for _ in row)
                self.conn.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", list(row.values()))
            n += 1
        return n

    def restore_sqlite(self, source: Path | str) -> None:
        """Substitui a base de dados atual por uma cópia .sqlite (faz backup antes)."""
        backup = self.path.with_suffix(f".antes-de-restaurar-{datetime.now():%Y%m%d-%H%M%S}.sqlite")
        self.backup_sqlite(backup)
        with self._lock:
            self.conn.close()
            shutil.copyfile(source, self.path)
            self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
