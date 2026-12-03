import json
import os
import tempfile
from dataclasses import dataclass, field
from typing import Any

from app.site_config import SITE_CONFIG_DIR_ENV


FEATURE_CONFIG_SCHEMA_VERSION = 1
DEFAULT_FEATURE_CONFIG_DIR = "/app/data/site"
FEATURE_CONFIG_FILENAME = "feature-config.json"
FEATURE_CONFIG_DIR_ENV = "PCC_FEATURE_CONFIG_DIR"

TECHNICAL_STATES = frozenset({
    "available",
    "partially_available",
    "not_configured",
    "unavailable",
    "unsupported",
})

FEATURE_DEFINITIONS = {
    "overview": {
        "label": "Overview",
        "optional": False,
        "dependencies": (),
        "polling": False,
        "onboarding": None,
    },
    "containers": {
        "label": "Containers",
        "optional": False,
        "dependencies": ("proxmox",),
        "polling": True,
        "onboarding": {"priority": 10, "core": True, "action": "proxmox"},
    },
    "apps": {
        "label": "Apps",
        "optional": True,
        "dependencies": ("docker",),
        "polling": True,
        "onboarding": {"priority": 20, "core": False, "action": "managed_app_host"},
    },
    "network": {
        "label": "Xarxa",
        "optional": True,
        "dependencies": ("network",),
        "polling": True,
        "onboarding": {"priority": 30, "core": False, "action": "network"},
    },
    "proxy": {
        "label": "Proxy / Dominis",
        "optional": True,
        "dependencies": ("npm",),
        "polling": True,
        "onboarding": {"priority": 40, "core": False, "action": "proxy"},
    },
    "disks": {
        "label": "Discos",
        "optional": False,
        "dependencies": ("proxmox", "truenas"),
        "polling": True,
        "onboarding": {"priority": 50, "core": True, "action": "proxmox"},
    },
    "backups": {
        "label": "Backups",
        "optional": True,
        "dependencies": ("proxmox",),
        "polling": False,
        "onboarding": None,
    },
    "projects": {
        "label": "Projectes",
        "optional": True,
        "dependencies": (),
        "polling": False,
        "onboarding": None,
    },
}


@dataclass(frozen=True)
class FeaturePreference:
    feature_id: str
    enabled: bool = True
    setup_skipped: bool = False

    def __post_init__(self):
        feature_id = str(self.feature_id or "").strip()
        if feature_id not in FEATURE_DEFINITIONS:
            raise ValueError(f"Unknown feature id: {feature_id}")
        if not FEATURE_DEFINITIONS[feature_id]["optional"] and not self.enabled:
            raise ValueError(f"Required feature cannot be disabled: {feature_id}")
        if not FEATURE_DEFINITIONS[feature_id]["optional"] and self.setup_skipped:
            raise ValueError(f"Required feature setup cannot be skipped: {feature_id}")
        object.__setattr__(self, "feature_id", feature_id)
        object.__setattr__(self, "enabled", bool(self.enabled))
        object.__setattr__(self, "setup_skipped", bool(self.setup_skipped))

    def to_dict(self):
        return {
            "enabled": self.enabled,
            "setup_skipped": self.setup_skipped,
        }


@dataclass(frozen=True)
class FeatureConfig:
    features: dict[str, FeaturePreference] = field(default_factory=dict)
    schema_version: int = FEATURE_CONFIG_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != FEATURE_CONFIG_SCHEMA_VERSION:
            raise UnsupportedFeatureConfigSchemaError(
                f"Unsupported feature config schema: {self.schema_version}"
            )

        normalized = {}
        for feature_id in FEATURE_DEFINITIONS:
            pref = self.features.get(feature_id)
            if pref is None:
                pref = FeaturePreference(feature_id, True)
            elif not isinstance(pref, FeaturePreference):
                pref = FeaturePreference(
                    feature_id,
                    bool((pref or {}).get("enabled", True)),
                    bool((pref or {}).get("setup_skipped", False)),
                )
            normalized[feature_id] = pref
        object.__setattr__(self, "features", normalized)

    def enabled(self, feature_id):
        pref = self.features.get(feature_id)
        return bool(pref.enabled) if pref else False

    def with_enabled(self, feature_id, enabled):
        feature_id = str(feature_id or "").strip()
        if feature_id not in FEATURE_DEFINITIONS:
            raise ValueError(f"Unknown feature id: {feature_id}")

        updated = dict(self.features)
        current = updated.get(feature_id) or FeaturePreference(feature_id)
        updated[feature_id] = FeaturePreference(
            feature_id,
            bool(enabled),
            current.setup_skipped,
        )
        return FeatureConfig(features=updated, schema_version=self.schema_version)

    def with_setup_skipped(self, feature_id, skipped):
        feature_id = str(feature_id or "").strip()
        if feature_id not in FEATURE_DEFINITIONS:
            raise ValueError(f"Unknown feature id: {feature_id}")
        current = self.features.get(feature_id) or FeaturePreference(feature_id)
        updated = dict(self.features)
        updated[feature_id] = FeaturePreference(
            feature_id,
            current.enabled,
            bool(skipped),
        )
        return FeatureConfig(features=updated, schema_version=self.schema_version)

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "features": {
                feature_id: pref.to_dict()
                for feature_id, pref in self.features.items()
            },
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Feature config must be an object.")

        schema_version = data.get("schema_version")
        if schema_version != FEATURE_CONFIG_SCHEMA_VERSION:
            raise UnsupportedFeatureConfigSchemaError(
                f"Unsupported feature config schema: {schema_version}"
            )

        raw = data.get("features") or {}
        if not isinstance(raw, dict):
            raise ValueError("Feature config features must be an object.")

        return cls(
            schema_version=schema_version,
            features={
                feature_id: FeaturePreference(
                    feature_id,
                    bool(value.get("enabled", True)),
                    bool(value.get("setup_skipped", False)),
                )
                for feature_id, value in raw.items()
                if feature_id in FEATURE_DEFINITIONS
            },
        )


class FeatureConfigError(RuntimeError):
    pass


class UnsupportedFeatureConfigSchemaError(FeatureConfigError):
    pass


@dataclass(frozen=True)
class FeatureConfigLoadResult:
    status: str
    config: FeatureConfig
    path: str | None = None
    error: str | None = None


def empty_feature_config():
    return FeatureConfig()


def feature_config_path(root=None):
    root = root or os.environ.get(
        FEATURE_CONFIG_DIR_ENV,
        os.environ.get(
            SITE_CONFIG_DIR_ENV,
            DEFAULT_FEATURE_CONFIG_DIR,
        ),
    )
    return os.path.join(root, FEATURE_CONFIG_FILENAME)


def _atomic_json(path, data):
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    os.chmod(directory, 0o700)

    fd, tmp = tempfile.mkstemp(
        prefix=".feature-config.",
        suffix=".tmp",
        dir=directory,
        text=True,
    )
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(
                data,
                handle,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(tmp, path)
        os.chmod(path, 0o600)

        dir_fd = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except Exception:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def save_feature_config(config, root=None):
    path = feature_config_path(root)
    _atomic_json(path, config.to_dict())
    return path


def load_feature_config(root=None, create=True):
    path = feature_config_path(root)

    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        config = empty_feature_config()
        if create:
            save_feature_config(config, root=root)
        return FeatureConfigLoadResult("fresh", config, path=path)
    except json.JSONDecodeError as exc:
        return FeatureConfigLoadResult(
            "invalid",
            empty_feature_config(),
            path=path,
            error=str(exc),
        )

    try:
        config = FeatureConfig.from_dict(data)
    except UnsupportedFeatureConfigSchemaError as exc:
        return FeatureConfigLoadResult(
            "unsupported_schema",
            empty_feature_config(),
            path=path,
            error=str(exc),
        )
    except Exception as exc:
        return FeatureConfigLoadResult(
            "invalid",
            empty_feature_config(),
            path=path,
            error=str(exc),
        )

    return FeatureConfigLoadResult("valid", config, path=path)


def activate_feature_config(config, *, status="valid", path=None, error=None):
    global FEATURE_CONFIG
    global FEATURE_CONFIG_LOAD_RESULT

    FEATURE_CONFIG = config
    FEATURE_CONFIG_LOAD_RESULT = FeatureConfigLoadResult(
        status,
        config,
        path=path or feature_config_path(),
        error=error,
    )
    return FEATURE_CONFIG_LOAD_RESULT


def merge_feature_states(technical_states: dict[str, Any], config=None):
    config = config or FEATURE_CONFIG
    merged = {}

    for feature_id, definition in FEATURE_DEFINITIONS.items():
        technical = dict(technical_states.get(feature_id) or {})
        technical_status = str(
            technical.get("status")
            or ("available" if technical.get("available") else "unavailable")
        )
        if technical_status not in TECHNICAL_STATES:
            technical_status = "unavailable"

        enabled = config.enabled(feature_id)
        visible = feature_id == "overview" or enabled
        navigation_visible = visible and (
            technical_status != "unsupported" or definition["optional"]
        )

        if feature_id == "proxy":
            navigation_visible = visible and bool(technical.get("available"))

        merged[feature_id] = {
            "id": feature_id,
            "label": definition["label"],
            "enabled": enabled,
            "can_enable": feature_id != "proxy" or bool(technical.get("available")),
            "optional": bool(definition["optional"]),
            "configured": bool(technical.get("configured")),
            "available": bool(technical.get("available")),
            "status": technical_status,
            "technical_state": technical_status,
            "technical": technical,
            "dependencies": list(definition["dependencies"]),
            "navigation_visible": navigation_visible,
            "guidance_skipped": bool(pref.setup_skipped) if (pref := config.features.get(feature_id)) else False,
            "polling_eligible": bool(
                enabled
                and (feature_id != "proxy" or bool(technical.get("available")))
                and definition["polling"]
                and technical_status in {
                    "available",
                    "partially_available",
                    "unavailable",
                }
            ),
        }

    return merged


FEATURE_CONFIG_LOAD_RESULT = load_feature_config()
FEATURE_CONFIG = FEATURE_CONFIG_LOAD_RESULT.config
