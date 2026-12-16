"""Shared pytest fixtures."""

from copy import deepcopy

import pytest

from rhos_lightspeed_tests import CONFIG_KEY
from rhos_lightspeed_tests.lib.client import RHOSLightspeedClient
from rhos_lightspeed_tests.lib.config import load_config


@pytest.fixture
def config(pytestconfig):
    if CONFIG_KEY in pytestconfig.stash:
        return deepcopy(pytestconfig.stash[CONFIG_KEY])
    return load_config()


@pytest.fixture
def client(config):
    ls = config["rhos_lightspeed"]
    return RHOSLightspeedClient(
        base_url=ls["base_url"],
        api_prefix=ls["api_prefix"],
        token=ls["token"],
        timeout=ls["timeout"],
        verify_tls=ls["verify_tls"],
    )
