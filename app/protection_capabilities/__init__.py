from app.protection_capabilities.http_api_backup import run as run_http_api_backup


CAPABILITIES={
    "http_api_backup":run_http_api_backup,
}


def run_capability(name,action,host,session_id):
    handler=CAPABILITIES.get(name)

    if not handler:
        raise RuntimeError(
            "Unknown protection capability: %s" % name
        )

    return handler(action,host,session_id)
