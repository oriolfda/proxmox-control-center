import importlib.util
import json
import sys
import tempfile
import traceback
from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from jinja2 import Environment, FileSystemLoader
from pydantic import BaseModel


app = FastAPI(title="URIester App Renderer")


class RenderRequest(BaseModel):
    files: dict[str, str]
    values: dict


@app.get("/health")
async def health():
    return {
        "ok": True,
        "service": "uriester-renderer",
        "privileged": False,
    }


def _safe_path(root: Path, relative: str) -> Path:
    relative = relative.lstrip("/")
    target = (root / relative).resolve()
    root = root.resolve()

    if target != root and root not in target.parents:
        raise ValueError(f"Unsafe bundle path: {relative}")

    return target


def _find_library(templates: Path) -> Path:
    library_root = templates / "library"

    candidates = sorted(
        path
        for path in library_root.glob("base_v*")
        if path.is_dir() and (path / "__init__.py").exists()
    )

    if len(candidates) != 1:
        raise ValueError(
            f"Expected exactly one TrueNAS renderer library, found {len(candidates)}"
        )

    return candidates[0]


def _load_ix_lib(library_path: Path):
    import types

    ix_lib = types.ModuleType("ix_lib")
    ix_lib.__path__ = [str(library_path.parent)]
    sys.modules["ix_lib"] = ix_lib

    base_name = "ix_lib.base"
    init_file = library_path / "__init__.py"

    spec = importlib.util.spec_from_file_location(
        base_name,
        init_file,
        submodule_search_locations=[str(library_path)],
    )

    if spec is None or spec.loader is None:
        raise ValueError("Unable to load TrueNAS renderer library")

    base = importlib.util.module_from_spec(spec)
    sys.modules[base_name] = base
    spec.loader.exec_module(base)
    ix_lib.base = base

    render_module = importlib.import_module("ix_lib.base.render")
    base.render = render_module

    return ix_lib


def _render_bundle(files: dict[str, str], values: dict):
    with tempfile.TemporaryDirectory(prefix="uriester-render-") as tmp:
        root = Path(tmp)

        for relative, content in files.items():
            if not isinstance(relative, str) or not isinstance(content, str):
                raise ValueError("Invalid bundle file")

            target = _safe_path(root, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        templates = root / "templates"
        compose_template = templates / "docker-compose.yaml"

        if not compose_template.is_file():
            raise ValueError("Bundle does not contain templates/docker-compose.yaml")

        library_path = _find_library(templates)
        ix_lib = _load_ix_lib(library_path)

        env = Environment(
            loader=FileSystemLoader(str(templates)),
            extensions=["jinja2.ext.do"],
            autoescape=False,
            keep_trailing_newline=True,
        )

        template = env.get_template("docker-compose.yaml")
        rendered_text = template.render(
            values=values,
            ix_lib=ix_lib,
        )

        rendered = yaml.safe_load(rendered_text)

        if not isinstance(rendered, dict):
            raise ValueError("Rendered Compose is not an object")

        services = rendered.get("services")
        if not isinstance(services, dict) or not services:
            raise ValueError("Rendered Compose contains no services")

        return {
            "compose": rendered,
            "library": library_path.name,
            "services": sorted(services.keys()),
        }


@app.post("/render")
async def render(request: RenderRequest):
    try:
        result = _render_bundle(request.files, request.values)
        return {
            "ok": True,
            **result,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "type": exc.__class__.__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
            },
        )
