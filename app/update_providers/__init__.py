from app.update_providers.immich import assess as assess_immich
from app.update_providers.immich_preflight import (
    run_preflight as preflight_immich,
)
from app.update_providers.docker_compose import (
    assess as assess_docker_compose,
    run_preflight as preflight_docker_compose,
)


PROVIDERS = {
    "immich": {
        "name": "immich",
        "assess": assess_immich,
        "preflight": preflight_immich,
    },
    "radarr": {
        "name": "docker-compose",
        "assess": assess_docker_compose,
        "preflight": preflight_docker_compose,
    },
}


def get_provider(item):
    if not item:
        return None

    return PROVIDERS.get(item.get("name"))
