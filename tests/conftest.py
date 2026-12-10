import pytest

from hub import JUPYTERHUB_CONFIG, JupyterHubInstance


@pytest.fixture(scope="session")
def site_root(tmp_path_factory):
    """Directory where the proxy looks for MyST projects"""
    return tmp_path_factory.mktemp("sites")


@pytest.fixture(scope="session")
def jupyterhub(site_root, tmp_path_factory):
    """One JupyterHub for the whole test session"""
    hub_dir = tmp_path_factory.mktemp("hub")
    with JupyterHubInstance(JUPYTERHUB_CONFIG, site_root, hub_dir) as hub:
        yield hub
