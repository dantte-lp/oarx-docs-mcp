"""Entry point: python -m oarx_docs_mcp"""

import logging

from oarx_docs_mcp.server import mcp, preload

logging.basicConfig(level=logging.INFO)
preload()
mcp.run()
