"""
Minimal JupyterHub configuration for testing jupyter-myst-build-proxy

Note: The 'c' object is provided by JupyterHub at runtime.
"""

import os
import sys

# Use DummyAuthenticator - allows any username/password
c.JupyterHub.authenticator_class = 'dummy'

# Allow any user to login (for testing)
c.Authenticator.allowed_users = {'testuser', 'myst-build', 'alice', 'bob'}
c.Authenticator.admin_users = {'testuser'}

# Use SimpleLocalProcessSpawner - spawns servers as local processes
c.JupyterHub.spawner_class = 'simple'

# Don't redirect to /hub/home after login
c.Authenticator.auto_login = False

# Bind to localhost only for security
c.JupyterHub.ip = '127.0.0.1'
c.JupyterHub.port = 8000

# Set the base URL
c.JupyterHub.base_url = '/'

# Configure single-user servers
c.Spawner.default_url = '/lab'
c.Spawner.cmd = [sys.executable, '-m', 'jupyter', 'labhub']

# Directories created by the test fixtures (see conftest.py): the MyST sites
# under test, and the hub's own files and users' home directories. Run the
# tests with pytest rather than starting this hub by hand.
try:
    site_root = os.environ['MYST_TEST_SITE_ROOT']
    hub_dir = os.environ['MYST_TEST_HUB_DIR']
except KeyError as e:
    sys.exit(f"{e} is not set: run the tests with pytest, which starts this hub")

# SimpleLocalProcessSpawner defaults to /tmp/{username}
c.SimpleLocalProcessSpawner.home_dir_template = os.path.join(hub_dir, 'users', '{username}')

c.Spawner.notebook_dir = site_root

# Set environment variables for spawned servers
c.Spawner.environment = {
    'JUPYTER_ENABLE_LAB': '1',
    'JUPYTER_MYST_BUILD_PROXY_DIR': site_root,
    'JUPYTER_MYST_BUILD_PROXY_POSTBUILD': '1',  # Inject the Rebuild button
}

# Disable HTTPS for testing
c.JupyterHub.ssl_key = ''
c.JupyterHub.ssl_cert = ''

# Increase timeout for slower builds
c.Spawner.http_timeout = 120
c.Spawner.start_timeout = 120

# Log level
c.JupyterHub.log_level = 'INFO'
c.Spawner.log_level = 'INFO'

# Keep the hub's database and cookie secret out of the source tree
c.JupyterHub.cookie_secret_file = os.path.join(hub_dir, 'jupyterhub_cookie_secret')
c.JupyterHub.db_url = 'sqlite:///' + os.path.join(hub_dir, 'jupyterhub.sqlite')

# Shutdown the hub after tests (optional, can be set via API)
c.JupyterHub.shutdown_on_logout = False
