"""
Helpers for running a local JupyterHub in the integration tests.

The hub, its single-user servers and the MyST sites under test all work in
temporary directories that the fixtures in conftest.py create, so the tests
never read or write the home directory.
"""

import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import requests

JUPYTERHUB_URL = "http://127.0.0.1:8000"
JUPYTERHUB_CONFIG = Path(__file__).parent / "jupyterhub_config.py"
TEST_SITE_DIR = Path(__file__).parent / "test-site"

# Never copy a local build of the fixture site: the proxy would serve the stale
# build instead of building the site under test.
IGNORE_BUILD = shutil.ignore_patterns("_build")


def copy_test_site(dest):
    """Copy the fixture MyST site to dest, replacing anything there"""
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(TEST_SITE_DIR, dest, ignore=IGNORE_BUILD)
    return dest


class JupyterHubInstance:
    """
    Context manager for running JupyterHub.

    site_root is where the proxy looks for MyST projects. hub_dir holds the
    hub's database, cookie secret, logs and the users' home directories.
    """

    def __init__(self, config_file, site_root, hub_dir):
        self.config_file = config_file
        self.site_root = Path(site_root)
        self.hub_dir = Path(hub_dir)
        self.process = None

    def __enter__(self):
        print(f"Starting JupyterHub with config: {self.config_file}")
        print(f"MyST sites in: {self.site_root}; hub files in: {self.hub_dir}")

        self.stdout_log = self.hub_dir / "jupyterhub_stdout.log"
        self.stderr_log = self.hub_dir / "jupyterhub_stderr.log"
        # Use files instead of PIPE to avoid deadlock
        self.stdout_file = open(self.stdout_log, "w")
        self.stderr_file = open(self.stderr_log, "w")

        env = {
            **os.environ,
            "MYST_TEST_SITE_ROOT": str(self.site_root),
            "MYST_TEST_HUB_DIR": str(self.hub_dir),
        }
        self.process = subprocess.Popen(
            ["jupyterhub", "-f", str(self.config_file)],
            cwd=self.hub_dir,
            env=env,
            stdout=self.stdout_file,
            stderr=self.stderr_file,
            text=True,
        )

        # Wait for JupyterHub to be ready
        for _ in range(30):
            try:
                response = requests.get(f"{JUPYTERHUB_URL}/hub/api", timeout=1)
                if response.status_code == 200:
                    print("JupyterHub is ready!")
                    return self
            except requests.exceptions.ConnectionError:
                pass
            time.sleep(1)

        self.__exit__(None, None, None)
        print("JupyterHub failed to start. Logs:")
        for log in (self.stdout_log, self.stderr_log):
            print(f"\n=== {log} ===")
            print(log.read_text()[-1000:])
        raise RuntimeError("JupyterHub failed to start within 30 seconds")

    def __exit__(self, exc_type, exc_val, exc_tb):
        print("Shutting down JupyterHub...")
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.stdout_file.close()
        self.stderr_file.close()


def login_and_get_cookie(username, password=""):
    """Login to JupyterHub and return a logged-in requests session"""
    session = requests.Session()

    # Get the login page to retrieve CSRF token
    login_page = session.get(f"{JUPYTERHUB_URL}/hub/login")
    csrf_match = re.search(r'name="_xsrf"\s+value="([^"]+)"', login_page.text)
    if not csrf_match:
        raise RuntimeError("Could not find CSRF token in login page")

    # Login with dummy authenticator (any password works)
    response = session.post(
        f"{JUPYTERHUB_URL}/hub/login",
        data={
            "username": username,
            "password": password or "dummy",
            "_xsrf": csrf_match.group(1),
        },
        allow_redirects=True,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Login failed for user {username}: {response.status_code}")

    return session


def _server_ready(session, username):
    try:
        response = session.get(
            f"{JUPYTERHUB_URL}/user/{username}/api", allow_redirects=False, timeout=1
        )
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False


def spawn_server(session, username):
    """Spawn a single-user server for the given user and wait until it is ready"""
    print(f"Spawning server for user: {username}")
    if _server_ready(session, username):
        print(f"Server already running for user: {username}")
        return True

    session.post(f"{JUPYTERHUB_URL}/hub/spawn/{username}", allow_redirects=False)
    for _ in range(60):
        if _server_ready(session, username):
            print(f"Server ready for user: {username}")
            return True
        time.sleep(1)

    raise RuntimeError(f"Server failed to spawn for user {username}")
