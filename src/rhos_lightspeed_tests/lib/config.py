"""Configuration management for RHOS Lightspeed tests."""

import os
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    PositiveFloat,
    PositiveInt,
    ValidationError,
)

DEFAULT_CONFIG_PATH = Path(__file__).with_name("default.yaml")


def _validate_url(value: str) -> str:
    if value:
        HttpUrl(value)
    return value


ServiceURL = Annotated[str, AfterValidator(_validate_url)]


class _Section(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )


class LightspeedStack(_Section):
    container: str = ""
    label_selector: str = ""


class Lightspeed(_Section):
    base_url: ServiceURL = Field(min_length=1)
    api_prefix: str = Field(pattern=r"^/")
    timeout: PositiveInt
    verify_tls: bool
    namespace: str = ""
    lightspeed_stack: LightspeedStack = LightspeedStack()


class Query(_Section):
    default_question: str = Field(min_length=1)


class Goose(_Section):
    model: str = ""


class Prometheus(_Section):
    url: ServiceURL = ""
    ca_cert_path: str = ""
    api_timeout: PositiveFloat = 10.0
    scrape_timeout: PositiveFloat = 120.0


class OpenShift(_Section):
    service_account_token_path: str = ""
    api_server_ca_cert_path: str = ""
    kubeconfig_path: str = ""
    timeout: PositiveInt = 300


class AssistantPod(_Section):
    namespace: str = ""
    name: str = ""


class Config(_Section):
    rhos_lightspeed: Lightspeed
    query: Query
    goose: Goose = Goose()
    prometheus: Prometheus = Prometheus()
    openshift: OpenShift = OpenShift()
    openstack_assistant_pod: AssistantPod = AssistantPod()


def load_config(config_path: str | None = None) -> dict:
    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
    try:
        with path.open(encoding="utf-8") as f:
            config = Config.model_validate(yaml.safe_load(f), strict=True)
    except (OSError, UnicodeError, yaml.YAMLError, ValidationError) as exc:
        raise ValueError(f"Cannot load configuration {path}: {exc}") from exc

    ls = config.rhos_lightspeed
    ls.base_url = os.environ.get("RHOS_LIGHTSPEED_URL", ls.base_url)
    ls.namespace = os.environ.get("RHOS_LIGHTSPEED_NAMESPACE", ls.namespace)
    stack = ls.lightspeed_stack
    stack.container = os.environ.get("RHOS_LIGHTSPEED_STACK_CONTAINER", stack.container)
    stack.label_selector = os.environ.get(
        "RHOS_LIGHTSPEED_STACK_LABEL_SELECTOR", stack.label_selector
    )
    config.goose.model = os.environ.get("RHOS_LIGHTSPEED_MODEL", config.goose.model)

    for name in ("prometheus", "openshift", "openstack_assistant_pod"):
        section = getattr(config, name)
        for field in type(section).model_fields:
            variable = f"RHOS_LIGHTSPEED_{name}_{field}".upper()
            if variable in os.environ:
                setattr(section, field, os.environ[variable])

    result = config.model_dump()
    result["rhos_lightspeed"]["token"] = os.environ.get("RHOS_LIGHTSPEED_TOKEN", "")
    return result
