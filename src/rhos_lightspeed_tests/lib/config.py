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


def _http_origin(value: str) -> str:
    url = HttpUrl(value)
    if url.path != "/" or any(
        part is not None
        for part in (url.username, url.password, url.query, url.fragment)
    ):
        raise ValueError(
            "expected an HTTP(S) origin with only a scheme, host and optional port"
        )
    return str(url).removesuffix("/")


def _optional_http_url(value: str) -> str:
    return str(HttpUrl(value)) if value else ""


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
    base_url: Annotated[str, AfterValidator(_http_origin)]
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
    url: Annotated[str, AfterValidator(_optional_http_url)] = ""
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


def _apply_env_override(section: _Section, field: str, variable: str) -> None:
    value = os.environ.get(variable)
    if value is None:
        return
    try:
        setattr(section, field, value)
    except ValidationError as exc:
        raise ValueError(f"Invalid environment variable {variable}: {exc}") from exc


def load_config(config_path: str | None = None) -> dict:
    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
    try:
        with path.open(encoding="utf-8") as f:
            config = Config.model_validate(yaml.safe_load(f), strict=True)
    except (OSError, UnicodeError, yaml.YAMLError, ValidationError) as exc:
        raise ValueError(f"Cannot load configuration {path}: {exc}") from exc

    ls = config.rhos_lightspeed
    _apply_env_override(ls, "base_url", "RHOS_LIGHTSPEED_URL")
    _apply_env_override(ls, "namespace", "RHOS_LIGHTSPEED_NAMESPACE")
    stack = ls.lightspeed_stack
    _apply_env_override(stack, "container", "RHOS_LIGHTSPEED_STACK_CONTAINER")
    _apply_env_override(stack, "label_selector", "RHOS_LIGHTSPEED_STACK_LABEL_SELECTOR")
    _apply_env_override(config.goose, "model", "RHOS_LIGHTSPEED_MODEL")

    for name in ("prometheus", "openshift", "openstack_assistant_pod"):
        section = getattr(config, name)
        for field in type(section).model_fields:
            variable = f"RHOS_LIGHTSPEED_{name}_{field}".upper()
            _apply_env_override(section, field, variable)

    result = config.model_dump()
    result["rhos_lightspeed"]["token"] = os.environ.get("RHOS_LIGHTSPEED_TOKEN", "")
    return result
