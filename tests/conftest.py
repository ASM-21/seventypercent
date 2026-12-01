import pytest

from seventypercent import registry


def _have_data() -> bool:
    try:
        for key, src in registry.SOURCES.items():
            for path in src.files:
                if not registry.local_path(key, path).exists():
                    return False
        return True
    except Exception:
        return False


HAVE_DATA = _have_data()
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="run `seventypercent fetch` first")
