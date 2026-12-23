"""Zajednicka Spark sesija za sve testove."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipelines.spark_session import get_spark


@pytest.fixture(scope="session")
def spark():
    session = get_spark("tura-testovi")
    yield session
    session.stop()
