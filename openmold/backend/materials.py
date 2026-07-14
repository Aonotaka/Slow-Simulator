from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class MaterialDatabase:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._data: dict[str, Any] = {}

    def load(self) -> None:
        with self.db_path.open("r", encoding="utf-8") as handle:
            self._data = json.load(handle)

    def list_materials(self) -> list[dict[str, str]]:
        return [
            {
                "id": item["id"],
                "name": item["name"],
                "category": item.get("category", "Unknown"),
            }
            for item in self._data.get("materials", [])
        ]

    def get_material(self, material_id: str) -> dict[str, Any]:
        for item in self._data.get("materials", []):
            if item["id"] == material_id:
                return item
        raise KeyError(f"Material not found: {material_id}")
