import pytest

from pepscout.config import load_config


@pytest.fixture(scope="session")
def cfg():
    return load_config("klebsiella")


MAGAININ = "GIGKFLHSAKKFGKAFVGEIMNS"
