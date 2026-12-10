"""Check that the test JupyterHub starts.

Run this alone to diagnose hub startup problems: if the hub does not start,
the jupyterhub fixture prints the end of its logs.
"""

import requests

from hub import JUPYTERHUB_URL


def test_hub_starts(jupyterhub):
    response = requests.get(f"{JUPYTERHUB_URL}/hub/api", timeout=5)
    assert response.status_code == 200
