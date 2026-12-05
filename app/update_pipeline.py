from copy import deepcopy
from app.update_policy import resolve_policy
from app.image_variants import require_same_variant


PHASES = (
    "verify",
    "protect",
    "update",
    "validate",
    "refresh",
)


def _versioned_components(item, installed):
    result=[]

    for component in item.get("components",[]):
        image=str(component.get("image") or "")
        if not image or ":" not in image.rsplit("/",1)[-1]:
            continue

        tag=image.rsplit(":",1)[-1]

        if installed and tag==installed:
            result.append({
                "service":component.get("service") or component.get("name"),
                "image":image,
                "tag":tag,
            })

    return result


def build_plan(item, assessment):
    if not assessment.get("supported"):
        return {
            "supported":False,
            "status":"UNSUPPORTED",
            "reason":"Application is not available in the update catalog.",
            "phases":[],
        }

    installed=assessment.get("installed")
    latest=assessment.get("latest")
    components=_versioned_components(item,installed)

    if not installed or not latest:
        return {
            "supported":True,
            "status":"BLOCKED",
            "reason":"Installed or target version could not be determined.",
            "phases":[],
        }

    if not assessment.get("update_available"):
        return {
            "supported":True,
            "status":"CURRENT",
            "installed":installed,
            "target":latest,
            "phases":[],
        }

    if not item.get("compose_file") or not components:
        return {
            "supported":True,
            "status":"BLOCKED",
            "installed":installed,
            "target":latest,
            "reason":"Docker Compose metadata is incomplete.",
            "phases":[],
        }

    try:
        require_same_variant(installed, latest)
    except ValueError as exc:
        return {"supported":True,"status":"BLOCKED","reason":str(exc),"phases":[]}

    policy=resolve_policy(item,assessment)

    context={
        "compose_file":item["compose_file"],
        "installed":installed,
        "target":latest,
        "components":deepcopy(components),
        "services":[
            c["service"] for c in components if c.get("service")
        ],
    }

    if any(c["image"].rsplit(":",1)[0].endswith("/forgejo") for c in components):
        policy["validate"].append({"type":"forgejo_api"})

    phases=[]

    for phase_id in PHASES:
        actions=[]

        for definition in policy.get(phase_id,[]):
            action=dict(definition)
            action_type=action.get("type")

            if action_type in (
                "compose_config",
                "compose_backup",
                "compose_image_tag",
                "compose_pull",
                "compose_up",
                "version_match",
                "http_api_backup",
            ):
                action["compose_file"]=context["compose_file"]

            if action_type in (
                "version_match",
                "compose_image_tag",
            ):
                action["components"]=deepcopy(context["components"])

            if action_type=="version_match":
                action["installed"]=context["installed"]
                action["target"]=context["target"]

            if action_type=="compose_image_tag":
                action["from"]=context["installed"]
                action["to"]=context["target"]

            if action_type in (
                "compose_pull",
                "compose_up",
                "container_running",
                "http_api_backup",
            ):
                action["services"]=list(context["services"])

            if action_type=="container_running":
                action["compose_file"]=context["compose_file"]

            if action_type=="forgejo_api":
                action.update(compose_file=context["compose_file"], target=context["target"], services=list(context["services"]))

            actions.append(action)

        phases.append({
            "id":phase_id,
            "label":phase_id.replace("_"," ").title(),
            "actions":actions,
        })

    return {
        "supported":True,
        "status":"READY_FOR_PREFLIGHT",
        "installed":installed,
        "target":latest,
        "compose_dir":item.get("compose_dir"),
        "compose_file":item.get("compose_file"),
        "components":components,
        "phases":phases,
    }
