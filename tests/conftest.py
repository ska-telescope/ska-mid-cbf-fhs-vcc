import logging
import os
import sys

import pytest

utils_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "unit/vcc_grpc_client/utils"))
sys.path.append(utils_path)

@pytest.fixture(scope="session")
def logger():
    return logging.getLogger(__name__)
