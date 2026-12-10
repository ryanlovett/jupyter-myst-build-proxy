# Global variable to store the proxy base URL
# This will be set when the server starts
_PROXY_BASE_URL = None


def setup_myst():
    import os
    import sys
    import logging

    log = logging.getLogger(__name__)

    # This is the path suffix that jupyter-server-proxy adds
    PATH_INFO = "myst-build/"

    def _get_cmd(port, base_url="/"):
        global _PROXY_BASE_URL

        # Store the proxy base URL for use in rewrite_response
        _PROXY_BASE_URL = base_url

        # Default to cwd, but can be overridden with JUPYTER_MYST_BUILD_PROXY_DIR env var
        default_dir = os.environ.get("JUPYTER_MYST_BUILD_PROXY_DIR", os.getcwd())
        if not os.path.isabs(default_dir):
            default_dir = os.path.abspath(default_dir)

        # base_url from jupyter-server-proxy is the Jupyter server's base URL,
        # without our path_info:
        # - Local: "/"
        # - JupyterHub: "/user/{username}/"
        # Do not strip a trailing "/myst-build" from it: for a user named
        # "myst-build" that is part of the server's own base URL.
        jupyter_base_url = base_url.rstrip("/") or "/"

        log.info(f"Starting static server on port {port} in directory: {default_dir}")
        log.info(
            f"base_url from proxy: {base_url}, jupyter_base_url: {jupyter_base_url}"
        )

        static_server = os.path.join(os.path.dirname(__file__), "static_server.py")
        return [sys.executable, static_server, str(port), default_dir, jupyter_base_url]

    return {
        "command": _get_cmd,
        "timeout": 60,
        "absolute_url": False,
        "path_info": PATH_INFO,
        "launcher_entry": {
            "title": "MyST Build",
            "icon_path": os.path.join(os.path.dirname(__file__), "logo-square.svg"),
        },
    }
