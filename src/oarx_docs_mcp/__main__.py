"""Entry point: python -m oarx_docs_mcp"""

import logging

from oarx_docs_mcp.config import Settings
from oarx_docs_mcp.data_manager import DataManager
from oarx_docs_mcp.server import mcp, preload, settings as server_settings

logging.basicConfig(level=logging.INFO)

_settings = Settings()
_manager = DataManager(_settings)

# Ensure database is available (download if needed)
data_dir = _manager.ensure_database()

# Override server settings to point to the resolved database location
server_settings.data_dir = data_dir

preload()
mcp.run()
