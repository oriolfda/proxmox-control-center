import json
import os
import tempfile
from dataclasses import dataclass, field
from typing import Any

from app.feature_config import FEATURE_DEFINITIONS
from app.overview_widgets import validate_widget, PROVIDERS
from app.site_config import SITE_CONFIG_DIR_ENV


OVERVIEW_CONFIG_SCHEMA_VERSION = 1
DEFAULT_OVERVIEW_CONFIG_DIR = "/app/data/site"
OVERVIEW_CONFIG_FILENAME = "overview-config.json"
OVERVIEW_CONFIG_DIR_ENV = "PCC_OVERVIEW_CONFIG_DIR"

VALID_SIDES = frozenset({"top", "right", "bottom", "left"})
VALID_SIZES = frozenset({"compact", "medium", "large"})
VALID_RENDERERS = frozenset({"physical", "magnetic", "technical", "none"})
VALID_POSITIONING = frozenset({"free", "sticky"})

SIZE_UNITS = {
    "compact": (1, 1),
    "medium": (2, 1),
    "large": (2, 2),
}


@dataclass(frozen=True)
class OverviewZone:
    id: str
    type: str
    feature_id: str
    section_id: str = "main"
    size: str = "medium"
    visible: bool = True
    config: dict[str, Any] = field(default_factory=dict)
    x: float | None = None
    y: float | None = None
    w: float | None = None
    h: float | None = None

    def __post_init__(self):
        zone_id = str(self.id or "").strip()
        zone_type = str(self.type or "").strip()
        feature_id = str(self.feature_id or "").strip()
        section_id = str(self.section_id or "main").strip()
        size = str(self.size or "medium").strip()

        if not zone_id:
            raise ValueError("Zone id is required.")
        if not zone_type:
            raise ValueError(f"Zone type is required: {zone_id}")
        if feature_id not in FEATURE_DEFINITIONS:
            raise ValueError(f"Unknown zone feature: {feature_id}")
        if not section_id:
            raise ValueError(f"Zone section is required: {zone_id}")
        if size not in VALID_SIZES:
            raise ValueError(f"Invalid zone size: {size}")

        object.__setattr__(self, "id", zone_id)
        object.__setattr__(self, "type", zone_type)
        object.__setattr__(self, "feature_id", feature_id)
        object.__setattr__(self, "section_id", section_id)
        object.__setattr__(self, "size", size)
        object.__setattr__(self, "visible", bool(self.visible))
        config = dict(self.config or {})
        if zone_type == "widget":
            definition = validate_widget(config.get("widget"))
            if PROVIDERS[definition["provider"]][0] != feature_id:
                raise ValueError("Widget provider does not match zone feature")
            config = {"widget": definition, **({"accent": config["accent"]} if "accent" in config else {})}
        object.__setattr__(self, "config", config)
        object.__setattr__(self, "x", _optional_coordinate(self.x, "x", zone_id))
        object.__setattr__(self, "y", _optional_coordinate(self.y, "y", zone_id))
        object.__setattr__(self, "w", _optional_dimension(self.w, "w", zone_id))
        object.__setattr__(self, "h", _optional_dimension(self.h, "h", zone_id))

    def to_dict(self):
        data = {
            "id": self.id,
            "type": self.type,
            "feature_id": self.feature_id,
            "section_id": self.section_id,
            "size": self.size,
            "visible": self.visible,
            "config": dict(self.config),
        }
        if self.x is not None:
            data["x"] = self.x
        if self.y is not None:
            data["y"] = self.y
        if self.w is not None:
            data["w"] = self.w
        if self.h is not None:
            data["h"] = self.h
        return data

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Overview zone must be an object.")
        return cls(
            id=data.get("id"),
            type=data.get("type"),
            feature_id=data.get("feature_id"),
            section_id=data.get("section_id") or "main",
            size=data.get("size") or "medium",
            visible=bool(data.get("visible", True)),
            config=dict(data.get("config") or {}),
            x=data.get("x"),
            y=data.get("y"),
            w=data.get("w"),
            h=data.get("h"),
        )


@dataclass(frozen=True)
class OverviewConnection:
    zone_a: str
    side_a: str
    zone_b: str
    side_b: str
    anchor: int = 0

    def __post_init__(self):
        zone_a = str(self.zone_a or "").strip()
        zone_b = str(self.zone_b or "").strip()
        side_a = str(self.side_a or "").strip()
        side_b = str(self.side_b or "").strip()

        if not zone_a or not zone_b:
            raise ValueError("Connection zones are required.")
        if zone_a == zone_b:
            raise ValueError("Overview connection cannot target itself.")
        if side_a not in VALID_SIDES:
            raise ValueError(f"Invalid connection side: {side_a}")
        if side_b not in VALID_SIDES:
            raise ValueError(f"Invalid connection side: {side_b}")

        object.__setattr__(self, "zone_a", zone_a)
        object.__setattr__(self, "zone_b", zone_b)
        object.__setattr__(self, "side_a", side_a)
        object.__setattr__(self, "side_b", side_b)
        object.__setattr__(self, "anchor", int(self.anchor or 0))

    def normalized_key(self):
        left = (self.zone_a, self.side_a, self.zone_b, self.side_b)
        right = (self.zone_b, self.side_b, self.zone_a, self.side_a)
        return min(left, right)

    def to_dict(self):
        return {
            "zone_a": self.zone_a,
            "side_a": self.side_a,
            "zone_b": self.zone_b,
            "side_b": self.side_b,
            "anchor": self.anchor,
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Overview connection must be an object.")
        return cls(
            zone_a=data.get("zone_a"),
            side_a=data.get("side_a"),
            zone_b=data.get("zone_b"),
            side_b=data.get("side_b"),
            anchor=data.get("anchor") or data.get("order") or 0,
        )


@dataclass(frozen=True)
class OverviewSection:
    id: str
    title: str
    position: int = 0
    config: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        section_id = str(self.id or "").strip()
        title = str(self.title or "").strip()
        if not section_id:
            raise ValueError("Section id is required.")
        if not title:
            raise ValueError(f"Section title is required: {section_id}")
        object.__setattr__(self, "id", section_id)
        object.__setattr__(self, "title", title)
        object.__setattr__(self, "position", int(self.position or 0))
        object.__setattr__(self, "config", dict(self.config or {}))

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "position": self.position,
            "config": dict(self.config),
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Overview section must be an object.")
        return cls(
            id=data.get("id"),
            title=data.get("title"),
            position=data.get("position") or 0,
            config=dict(data.get("config") or {}),
        )


@dataclass(frozen=True)
class OverviewConfig:
    zones: tuple[OverviewZone, ...]
    connections: tuple[OverviewConnection, ...] = ()
    sections: tuple[OverviewSection, ...] = ()
    renderer: str = "physical"
    positioning: str = "free"
    canvas_margin: float = 32
    schema_version: int = OVERVIEW_CONFIG_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != OVERVIEW_CONFIG_SCHEMA_VERSION:
            raise UnsupportedOverviewConfigSchemaError(
                f"Unsupported overview config schema: {self.schema_version}"
            )

        renderer = str(self.renderer or "physical").strip()
        if renderer not in VALID_RENDERERS:
            raise ValueError(f"Invalid overview renderer: {renderer}")

        positioning = str(self.positioning or "free").strip()
        if positioning not in VALID_POSITIONING:
            raise ValueError(f"Invalid overview positioning: {positioning}")

        canvas_margin = _overview_canvas_margin(self.canvas_margin)

        zones = tuple(self.zones or ())
        zone_ids = [zone.id for zone in zones]
        if len(zone_ids) != len(set(zone_ids)):
            raise ValueError("Overview zone ids must be unique.")

        section_ids = {section.id for section in self.sections}
        if not section_ids:
            section_ids = {"main"}
            object.__setattr__(
                self,
                "sections",
                (OverviewSection("main", "Overview", 0),),
            )

        for zone in zones:
            if zone.section_id not in section_ids:
                raise ValueError(
                    f"Unknown section for zone {zone.id}: {zone.section_id}"
                )

        keys = set()
        used_ports = set()
        for connection in self.connections:
            if connection.zone_a not in zone_ids:
                raise ValueError(f"Unknown connection zone: {connection.zone_a}")
            if connection.zone_b not in zone_ids:
                raise ValueError(f"Unknown connection zone: {connection.zone_b}")

            key = connection.normalized_key()
            if key in keys:
                raise ValueError("Duplicate overview connection.")
            keys.add(key)

            ports = {
                (connection.zone_a, connection.side_a),
                (connection.zone_b, connection.side_b),
            }
            if used_ports.intersection(ports):
                raise ValueError("Conflicting overview connection port.")
            used_ports.update(ports)

        object.__setattr__(self, "zones", zones)
        object.__setattr__(self, "connections", tuple(self.connections or ()))
        object.__setattr__(self, "renderer", renderer)
        object.__setattr__(self, "positioning", positioning)
        object.__setattr__(self, "canvas_margin", canvas_margin)

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "renderer": self.renderer,
            "positioning": self.positioning,
            "canvas_margin": self.canvas_margin,
            "sections": [section.to_dict() for section in self.sections],
            "zones": [zone.to_dict() for zone in self.zones],
            "connections": [
                connection.to_dict()
                for connection in self.connections
            ],
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Overview config must be an object.")

        schema_version = data.get("schema_version")
        if schema_version != OVERVIEW_CONFIG_SCHEMA_VERSION:
            raise UnsupportedOverviewConfigSchemaError(
                f"Unsupported overview config schema: {schema_version}"
            )

        return cls(
            schema_version=schema_version,
            renderer=data.get("renderer") or "physical",
            positioning=data.get("positioning") or "free",
            canvas_margin=data.get("canvas_margin", 32),
            sections=tuple(
                OverviewSection.from_dict(item)
                for item in data.get("sections") or ()
            ),
            zones=tuple(
                OverviewZone.from_dict(item)
                for item in data.get("zones") or ()
            ),
            connections=tuple(
                OverviewConnection.from_dict(item)
                for item in data.get("connections") or ()
            ),
        )

    def with_renderer(self, renderer):
        return OverviewConfig(
            renderer=renderer,
            positioning=self.positioning,
            canvas_margin=self.canvas_margin,
            sections=self.sections,
            zones=self.zones,
            connections=self.connections,
            schema_version=self.schema_version,
        )

    def with_positioning(self, positioning):
        return OverviewConfig(
            renderer=self.renderer,
            positioning=positioning,
            canvas_margin=self.canvas_margin,
            sections=self.sections,
            zones=self.zones,
            connections=self.connections,
            schema_version=self.schema_version,
        )

    def with_canvas_margin(self, canvas_margin):
        return OverviewConfig(
            renderer=self.renderer,
            positioning=self.positioning,
            canvas_margin=canvas_margin,
            sections=self.sections,
            zones=self.zones,
            connections=self.connections,
            schema_version=self.schema_version,
        )


class OverviewConfigError(RuntimeError):
    pass


class UnsupportedOverviewConfigSchemaError(OverviewConfigError):
    pass


@dataclass(frozen=True)
class OverviewConfigLoadResult:
    status: str
    config: OverviewConfig
    path: str | None = None
    error: str | None = None


def _optional_coordinate(value, axis, zone_id):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"Invalid zone {axis} coordinate: {zone_id}")
    try:
        coordinate = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid zone {axis} coordinate: {zone_id}") from exc
    if not -10000 <= coordinate <= 10000:
        raise ValueError(f"Zone {axis} coordinate out of range: {zone_id}")
    if coordinate.is_integer():
        return int(coordinate)
    return coordinate


def _optional_dimension(value, axis, zone_id):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"Invalid zone {axis} dimension: {zone_id}")
    try:
        dimension = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid zone {axis} dimension: {zone_id}") from exc
    if not 1 <= dimension <= 12:
        raise ValueError(f"Zone {axis} dimension out of range: {zone_id}")
    if dimension.is_integer():
        return int(dimension)
    return dimension


def _overview_canvas_margin(value):
    if isinstance(value, bool):
        raise ValueError("Invalid overview canvas margin.")
    try:
        margin = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid overview canvas margin.") from exc
    if not 0 <= margin <= 96:
        raise ValueError("Overview canvas margin out of range.")
    if margin.is_integer():
        return int(margin)
    return margin


def default_overview_config():
    return OverviewConfig(
        renderer="physical",
        positioning="free",
        canvas_margin=32,
        sections=(OverviewSection("main", "Overview", 0),),
        zones=(
            OverviewZone(
                id="zone-containers",
                type="feature",
                feature_id="containers",
                section_id="main",
                size="large",
                x=0,
                y=0,
            ),
            OverviewZone(
                id="zone-disks",
                type="feature",
                feature_id="disks",
                section_id="main",
                size="medium",
                x=0,
                y=2,
            ),
        ),
        connections=(
            OverviewConnection(
                zone_a="zone-containers",
                side_a="bottom",
                zone_b="zone-disks",
                side_b="top",
            ),
        ),
    )


def overview_config_path(root=None):
    root = root or os.environ.get(
        OVERVIEW_CONFIG_DIR_ENV,
        os.environ.get(
            SITE_CONFIG_DIR_ENV,
            DEFAULT_OVERVIEW_CONFIG_DIR,
        ),
    )
    return os.path.join(root, OVERVIEW_CONFIG_FILENAME)


def _atomic_json(path, data):
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    os.chmod(directory, 0o700)

    fd, tmp = tempfile.mkstemp(
        prefix=".overview-config.",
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


def save_overview_config(config, root=None):
    path = overview_config_path(root)
    _atomic_json(path, config.to_dict())
    return path


def load_overview_config(root=None, create=True):
    path = overview_config_path(root)

    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        config = default_overview_config()
        if create:
            save_overview_config(config, root=root)
        return OverviewConfigLoadResult("fresh", config, path=path)
    except json.JSONDecodeError as exc:
        return OverviewConfigLoadResult(
            "invalid",
            default_overview_config(),
            path=path,
            error=str(exc),
        )

    try:
        config = OverviewConfig.from_dict(data)
    except UnsupportedOverviewConfigSchemaError as exc:
        return OverviewConfigLoadResult(
            "unsupported_schema",
            default_overview_config(),
            path=path,
            error=str(exc),
        )
    except Exception as exc:
        return OverviewConfigLoadResult(
            "invalid",
            default_overview_config(),
            path=path,
            error=str(exc),
        )

    return OverviewConfigLoadResult("valid", config, path=path)


def activate_overview_config(config, *, status="valid", path=None, error=None):
    global OVERVIEW_CONFIG
    global OVERVIEW_CONFIG_LOAD_RESULT

    OVERVIEW_CONFIG = config
    OVERVIEW_CONFIG_LOAD_RESULT = OverviewConfigLoadResult(
        status,
        config,
        path=path or overview_config_path(),
        error=error,
    )
    return OVERVIEW_CONFIG_LOAD_RESULT


def _zone_size(zone):
    if zone.w is not None and zone.h is not None:
        return zone.w, zone.h
    return SIZE_UNITS[zone.size]


def _zone_rect(zone, position):
    x, y = position
    w, h = _zone_size(zone)
    return {"x": x, "y": y, "w": w, "h": h}


def _rects_overlap(left, right):
    # Match overviewRectsOverlap in control-center.js: the trailing
    # grid gutter is not part of the rendered widget.
    gap_x = (18 + 0.01) / 176
    gap_y = (18 + 0.01) / 154
    return (
        left["x"] < right["x"] + right["w"] - gap_x
        and left["x"] + left["w"] - gap_x > right["x"]
        and left["y"] < right["y"] + right["h"] - gap_y
        and left["y"] + left["h"] - gap_y > right["y"]
    )


def _centered_offset(anchor_size, placed_size):
    return (anchor_size - placed_size) // 2


def _adjacent_position(anchor_position, anchor_zone, anchor_side, placed_zone):
    anchor_x, anchor_y = anchor_position
    anchor_w, anchor_h = _zone_size(anchor_zone)
    placed_w, placed_h = _zone_size(placed_zone)

    if anchor_side == "right":
        x = anchor_x + anchor_w
        y = anchor_y + _centered_offset(anchor_h, placed_h)
    elif anchor_side == "left":
        x = anchor_x - placed_w
        y = anchor_y + _centered_offset(anchor_h, placed_h)
    elif anchor_side == "bottom":
        x = anchor_x + _centered_offset(anchor_w, placed_w)
        y = anchor_y + anchor_h
    else:
        x = anchor_x + _centered_offset(anchor_w, placed_w)
        y = anchor_y - placed_h

    return x, y


def _graph_positions(zones, connections):
    positions = {}
    next_cluster_x = 0

    for zone in zones.values():
        if zone.id in positions:
            continue
        before_cluster = set(positions)
        positions[zone.id] = (next_cluster_x, 0)
        changed = True
        while changed:
            changed = False
            for connection in connections:
                if connection.zone_a not in zones or connection.zone_b not in zones:
                    continue
                if connection.zone_a in positions and connection.zone_b not in positions:
                    positions[connection.zone_b] = _adjacent_position(
                        positions[connection.zone_a],
                        zones[connection.zone_a],
                        connection.side_a,
                        zones[connection.zone_b],
                    )
                    changed = True
                elif connection.zone_b in positions and connection.zone_a not in positions:
                    positions[connection.zone_a] = _adjacent_position(
                        positions[connection.zone_b],
                        zones[connection.zone_b],
                        connection.side_b,
                        zones[connection.zone_a],
                    )
                    changed = True

        cluster_ids = set(positions) - before_cluster
        if cluster_ids:
            cluster_rects = [
                _zone_rect(zones[zone_id], positions[zone_id])
                for zone_id in cluster_ids
            ]
            next_cluster_x = max(
                next_cluster_x,
                max(rect["x"] + rect["w"] for rect in cluster_rects) + 1,
            )

    return positions


def layout_overview(config):
    zones = {zone.id: zone for zone in config.zones if zone.visible}
    graph_positions = _graph_positions(zones, config.connections)
    positions = {
        zone_id: (
            zones[zone_id].x
            if zones[zone_id].x is not None
            else graph_positions.get(zone_id, (0, 0))[0],
            zones[zone_id].y
            if zones[zone_id].y is not None
            else graph_positions.get(zone_id, (0, 0))[1],
        )
        for zone_id in zones
    }

    rects = {
        zone_id: _zone_rect(zones[zone_id], position)
        for zone_id, position in positions.items()
    }
    zone_ids = list(rects)
    for index, zone_id in enumerate(zone_ids):
        for other_id in zone_ids[index + 1:]:
            if _rects_overlap(rects[zone_id], rects[other_id]):
                raise ValueError(
                    f"Overview layout collision: {zone_id} and {other_id}"
                )

    cluster_id_by_zone = {}
    cluster_index = 0
    for zone_id in zones:
        if zone_id in cluster_id_by_zone:
            continue
        cluster_index += 1
        stack = [zone_id]
        cluster_id = f"cluster-{cluster_index}"
        while stack:
            current = stack.pop()
            if current in cluster_id_by_zone:
                continue
            cluster_id_by_zone[current] = cluster_id
            for connection in config.connections:
                if connection.zone_a == current and connection.zone_b in zones:
                    stack.append(connection.zone_b)
                if connection.zone_b == current and connection.zone_a in zones:
                    stack.append(connection.zone_a)

    return {
        "grid": {
            zone_id: {
                "x": positions[zone_id][0],
                "y": positions[zone_id][1],
                "w": _zone_size(zones[zone_id])[0],
                "h": _zone_size(zones[zone_id])[1],
                "cluster_id": cluster_id_by_zone.get(zone_id),
            }
            for zone_id in zones
        },
        "clusters": sorted(set(cluster_id_by_zone.values())),
    }


OVERVIEW_CONFIG_LOAD_RESULT = load_overview_config()
OVERVIEW_CONFIG = OVERVIEW_CONFIG_LOAD_RESULT.config
