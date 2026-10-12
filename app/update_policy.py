import json
import os


PROFILE_FILE=os.path.join(
    os.path.dirname(__file__),
    "update_profiles.json",
)


DEFAULT_POLICY={
    "verify":[
        {"type":"compose_config"},
        {"type":"version_match"},
    ],
    "protect":[
        {"type":"compose_backup"},
    ],
    "update":[
        {"type":"compose_image_tag"},
        {"type":"compose_pull"},
        {"type":"compose_up"},
    ],
    "validate":[
        {"type":"container_running"},
        {"type":"version_match"},
    ],
    "refresh":[
        {"type":"refresh_inventory"},
        {"type":"refresh_assessment"},
    ],
}


def _load_profiles():
    try:
        with open(PROFILE_FILE,"r",encoding="utf-8") as handle:
            data=json.load(handle)
    except FileNotFoundError:
        return {}
    except Exception as exc:
        raise RuntimeError(
            "Unable to load update profiles: %s" % exc
        )

    if not isinstance(data,dict):
        raise RuntimeError("Update profiles root must be an object.")

    applications=data.get("applications",{})

    if not isinstance(applications,dict):
        raise RuntimeError(
            "Update profiles applications must be an object."
        )

    return applications


def _profile_for(item):
    name=str(item.get("name") or "").strip().lower()

    if not name:
        return {}

    profile=_load_profiles().get(name,{})

    if not isinstance(profile,dict):
        return {}

    return profile


def resolve_policy(item,assessment,overrides=None):
    policy={
        phase:[dict(action) for action in actions]
        for phase,actions in DEFAULT_POLICY.items()
    }

    profile=_profile_for(item)
    protection=profile.get("protection",[])

    if isinstance(protection,list):
        policy["protect"].extend(
            dict(action)
            for action in protection
            if isinstance(action,dict) and action.get("type")
        )

    overrides=overrides or {}

    for phase,actions in overrides.items():
        if phase not in policy:
            continue

        if not isinstance(actions,list):
            continue

        policy[phase]=[
            dict(action)
            for action in actions
            if isinstance(action,dict) and action.get("type")
        ]

    return policy
