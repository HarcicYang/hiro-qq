import io
import pickle
from typing import Any

__all__ = ["load_legacy_pickle"]


class _LegacyUnpickler(pickle.Unpickler):
    def find_class(self, module: str, name: str) -> Any:
        if module == "lagrange":
            module = "hiro"
        elif module.startswith("lagrange."):
            module = f"hiro{module.removeprefix('lagrange')}"
        return super().find_class(module, name)


def load_legacy_pickle(data: bytes) -> Any:
    return _LegacyUnpickler(io.BytesIO(data)).load()
