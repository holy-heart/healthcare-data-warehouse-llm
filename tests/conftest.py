from pathlib import Path
import sys

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "evaluation"), str(RACINE / "scripts")]

from entrepot_hospitalier.base import BaseLocale  # noqa: E402
from entrepot_hospitalier.pipeline import executer  # noqa: E402


@pytest.fixture(scope="session")
def demo():
    """La base de démonstration chargée une fois, et le bilan du chargement."""
    base = BaseLocale()
    return base, executer(base)
