import re
import time
import httpx
from collections import Counter
from app.image_variants import compatible_target

CATALOG_URL="https://raw.githubusercontent.com/truenas/apps/master/catalog.json"
CACHE_TTL=900
_cache={"loaded_at":0,"apps":{}}

def normalize_name(value):
    return re.sub(r"[^a-z0-9]+","-",str(value or "").lower()).strip("-")

def version_tuple(value):
    if not value:
        return None
    m=re.match(
        r"^v?(\d+)\.(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[-+_].*)?$",
        str(value).strip()
    )
    if not m:
        return None
    return tuple(int(x or 0) for x in m.groups())

def image_tag(image):
    image=str(image or "").strip()
    if not image or image=="local":
        return None
    tail=image.rsplit("/",1)[-1]
    if ":" not in tail:
        return None
    return tail.rsplit(":",1)[-1]

def image_repository_name(image):
    image=str(image or "").strip()
    if not image or image=="local":
        return None
    tail=image.rsplit("/",1)[-1]
    repository=tail.split("@",1)[0]
    if ":" in repository:
        repository=repository.rsplit(":",1)[0]
    return normalize_name(repository)

def installed_version(item):
    tags=[]
    for component in item.get("components",[]):
        tag=image_tag(component.get("image"))
        if tag and version_tuple(tag):
            tags.append(tag)
    if not tags:
        return None
    counts=Counter(tags)
    highest=max(counts.values())
    candidates=[tag for tag,count in counts.items() if count==highest]
    return candidates[0] if len(candidates)==1 else None

async def load_catalog(force=False):
    now=time.time()
    if not force and _cache["apps"] and now-_cache["loaded_at"]<CACHE_TTL:
        return _cache["apps"]

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(15.0),
        follow_redirects=True
    ) as client:
        response=await client.get(
            CATALOG_URL,
            headers={"User-Agent":"URIester-Control-Center"}
        )
        response.raise_for_status()
        raw=response.json()

    apps={}
    for train,entries in raw.items():
        if not isinstance(entries,dict):
            continue
        for catalog_name,entry in entries.items():
            if not isinstance(entry,dict):
                continue
            record=dict(entry)
            record["train"]=train
            record["catalog_name"]=catalog_name
            keys={
                normalize_name(catalog_name),
                normalize_name(entry.get("name")),
                normalize_name(entry.get("title")),
            }
            for key in keys:
                if key and key not in apps:
                    apps[key]=record

    _cache["apps"]=apps
    _cache["loaded_at"]=now
    return apps

async def assess(item):
    catalog=await load_catalog()

    candidates=[normalize_name(item.get("name"))]
    for component in item.get("components",[]):
        candidate=image_repository_name(component.get("image"))
        if candidate and candidate not in candidates:
            candidates.append(candidate)

    entry=None
    for candidate in candidates:
        entry=catalog.get(candidate)
        if entry:
            break

    if not entry:
        return {
            "supported":False,
            "source":"truenas-catalog",
            "status":"NOT_IN_CATALOG",
        }

    installed=installed_version(item)
    latest=entry.get("latest_app_version")
    if installed and latest:
        try:
            latest=compatible_target(installed, latest)
        except ValueError:
            latest=None
    installed_parsed=version_tuple(installed)
    latest_parsed=version_tuple(latest)

    update_available=None
    if installed_parsed and latest_parsed:
        update_available=latest_parsed>installed_parsed

    if update_available is True:
        status="UPDATE_AVAILABLE"
    elif update_available is False:
        status="CURRENT"
    else:
        status="UNKNOWN"

    return {
        "supported":True,
        "source":"truenas-catalog",
        "status":status,
        "installed":installed,
        "latest":latest,
        "update_available":update_available,
        "catalog":{
            "name":entry.get("name"),
            "title":entry.get("title"),
            "train":entry.get("train"),
            "catalog_version":entry.get("latest_version"),
            "app_version":entry.get("latest_app_version"),
            "human_version":entry.get("latest_human_version"),
            "last_update":entry.get("last_update"),
            "description":entry.get("description"),
            "home":entry.get("home"),
            "sources":entry.get("sources") or [],
        },
    }


_TELEMETRY_CACHE = {"ts": 0, "data": {}}

def _load_truenas_telemetry():
    import json
    import time
    import urllib.request

    now = time.time()

    if (
        _TELEMETRY_CACHE["data"]
        and now - _TELEMETRY_CACHE["ts"] < 3600
    ):
        return _TELEMETRY_CACHE["data"]

    try:
        req = urllib.request.Request(
            "https://telemetry.sys.truenas.net/apps/truenas-apps-stats.json",
            headers={
                "User-Agent": "URIester-Control-Center/1.0"
            },
        )

        with urllib.request.urlopen(req, timeout=8) as response:
            data = json.load(response)

        if isinstance(data, dict):
            _TELEMETRY_CACHE["ts"] = now
            _TELEMETRY_CACHE["data"] = data
            return data

    except Exception:
        pass

    return _TELEMETRY_CACHE["data"] or {}


def _truenas_deployments(entry):
    telemetry = _load_truenas_telemetry()

    train = str(entry.get("train") or "").lower()

    if train == "enterprise":
        telemetry_train = "Enterprise"
    elif train == "stable":
        telemetry_train = "Stable"
    else:
        telemetry_train = "Community"

    train_data = telemetry.get(telemetry_train) or {}

    app_name = str(entry.get("name") or "").lower()

    for name, count in train_data.items():
        if str(name).lower() == app_name:
            try:
                return int(count)
            except (TypeError, ValueError):
                return 0

    return 0


def catalog_entries(catalog):
    """Return every catalog application once, without normalized-name aliases."""
    seen=set()
    entries=[]

    for entry in catalog.values():
        catalog_name=str(entry.get("catalog_name") or "").strip()
        train=str(entry.get("train") or "").strip()
        identity=f"{train}:{catalog_name}"

        if not catalog_name or identity in seen:
            continue

        seen.add(identity)

        categories=entry.get("categories") or []
        if isinstance(categories,str):
            categories=[categories]
        categories=[
            str(value).strip()
            for value in categories
            if str(value).strip()
        ]

        icon=entry.get("icon_url") or entry.get("icon") or ""

        entries.append({
            "id":identity,
            "catalog_name":catalog_name,
            "name":entry.get("name") or catalog_name,
            "title":entry.get("title") or entry.get("name") or catalog_name,
            "description":entry.get("description") or "",
            "train":train,
            "categories":categories,
            "icon":icon,
            "app_version":entry.get("latest_app_version"),
            "catalog_version":entry.get("latest_version"),
            "human_version":entry.get("latest_human_version"),
            "last_update":entry.get("last_update"),
            "home":entry.get("home"),
            "sources":entry.get("sources") or [],
            "tags":entry.get("tags") or [],
            "screenshots":entry.get("screenshots") or [],
            "app_readme":entry.get("app_readme") or "",
            "capabilities":entry.get("capabilities") or [],
            "run_as_context":entry.get("run_as_context") or [],
            "maintainers":entry.get("maintainers") or [],
            "recommended":bool(entry.get("recommended")),
            "healthy":entry.get("healthy"),
            "healthy_error":entry.get("healthy_error"),
            "deployments":_truenas_deployments(entry),
        })

    entries.sort(
        key=lambda item:str(item.get("title") or "").lower()
    )
    return entries
