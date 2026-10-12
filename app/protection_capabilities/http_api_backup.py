import json
import shlex

from app.update_executor import _run_remote


def _single_service(action):
    services=[
        str(value).strip()
        for value in action.get("services",[])
        if str(value).strip()
    ]

    if len(services)!=1:
        raise RuntimeError(
            "http_api_backup requires exactly one service."
        )

    return services[0]


def _container(action,host):
    service=_single_service(action)

    raw=_run_remote(
        host,
        "docker inspect "
        + shlex.quote(service)
        + " --format '{{json .}}'",
    )

    data=json.loads(raw)

    if not (data.get("State") or {}).get("Running"):
        raise RuntimeError(
            "Protection target container is not running."
        )

    return service,data


def _host_path(container,container_path):
    matches=[]

    for mount in container.get("Mounts") or []:
        destination=str(mount.get("Destination") or "")

        if (
            container_path==destination
            or container_path.startswith(destination.rstrip("/")+"/")
        ):
            matches.append((
                len(destination),
                destination,
                mount.get("Source"),
            ))

    if not matches:
        raise RuntimeError(
            "Container path cannot be resolved to a host mount."
        )

    _,destination,source=max(matches)

    if not source:
        raise RuntimeError(
            "Host mount source is unavailable."
        )

    relative=container_path[len(destination):].lstrip("/")

    if relative:
        return source.rstrip("/")+"/"+relative

    return source


def _published_ports(container):
    result=[]
    seen=set()

    ports=(container.get("NetworkSettings") or {}).get(
        "Ports",
        {},
    )

    for container_port,bindings in ports.items():
        for binding in bindings or []:
            host_port=str(binding.get("HostPort") or "")

            if not host_port:
                continue

            key=(container_port,host_port)

            if key in seen:
                continue

            seen.add(key)

            result.append({
                "container_port":container_port,
                "host_port":host_port,
            })

    return result


def _http_port(container):
    ports=_published_ports(container)

    unique=sorted({
        value["host_port"]
        for value in ports
        if value.get("host_port")
    })

    if len(unique)!=1:
        raise RuntimeError(
            "HTTP endpoint cannot be inferred unambiguously "
            "from published ports."
        )

    return unique[0],ports


def _request_script(
    method,
    url,
    auth_file,
    auth_element,
    auth_header,
    body=None,
):
    payload=json.dumps(body) if body is not None else None

    script=[
        "import json",
        "import urllib.request",
        "import xml.etree.ElementTree as ET",
        "root=ET.parse(%r).getroot()" % auth_file,
        "secret=root.findtext(%r)" % auth_element,
        "assert secret, 'Authentication value not found'",
        "headers={%r:secret}" % auth_header,
    ]

    if payload is not None:
        script.extend([
            "body=json.dumps(%r).encode('utf-8')" % body,
            "headers['Content-Type']='application/json'",
        ])
    else:
        script.append("body=None")

    script.extend([
        "req=urllib.request.Request("
        "%r,data=body,headers=headers,method=%r)"
        % (url,method),
        "with urllib.request.urlopen(req,timeout=15) as response:",
        "    print(response.read().decode('utf-8'))",
    ])

    return "\n".join(script)


def inspect(action,host):
    service,container=_container(action,host)

    authentication=action.get("authentication") or {}

    if authentication.get("type")!="xml_element":
        raise RuntimeError(
            "Unsupported HTTP authentication source."
        )

    auth_container_file=authentication.get("file")
    auth_element=authentication.get("element")
    auth_header=authentication.get("header")

    if not all((
        auth_container_file,
        auth_element,
        auth_header,
    )):
        raise RuntimeError(
            "HTTP authentication configuration is incomplete."
        )

    auth_host_file=_host_path(
        container,
        auth_container_file,
    )

    port,published_ports=_http_port(container)

    api=action.get("api") or {}
    version=str(api.get("version") or "")
    artifacts=api.get("artifacts") or {}

    path=str(artifacts.get("path") or "").replace(
        "{version}",
        version,
    )

    if not path.startswith("/"):
        raise RuntimeError(
            "Artifact endpoint is unavailable."
        )

    url="http://127.0.0.1:%s%s" % (port,path)

    command=(
        "python3 - <<'PY'\n"
        + _request_script(
            str(artifacts.get("method") or "GET").upper(),
            url,
            auth_host_file,
            auth_element,
            auth_header,
        )
        + "\nPY"
    )

    raw=_run_remote(host,command)
    current=json.loads(raw)

    if not isinstance(current,list):
        raise RuntimeError(
            "Artifact endpoint did not return a list."
        )

    identity_field=artifacts.get("identity_field")

    if not identity_field:
        raise RuntimeError(
            "Artifact identity field is unavailable."
        )

    identities=[
        item.get(identity_field)
        for item in current
        if isinstance(item,dict)
        and item.get(identity_field) is not None
    ]

    return {
        "type":"http_api_backup",
        "service":service,
        "container_id":container.get("Id"),
        "published_ports":published_ports,
        "resolved_port":port,
        "authentication":{
            "type":"xml_element",
            "file":auth_host_file,
            "element":auth_element,
            "header":auth_header,
            "secret_loaded":True,
        },
        "artifacts":{
            "endpoint":path,
            "count":len(current),
            "identities":identities,
        },
        "verified":True,
    }


def run(action,host,session_id):
    raise RuntimeError(
        "http_api_backup execution is not enabled yet."
    )


def _resolve_path(value,version,command_id=None):
    result=str(value or "").replace(
        "{version}",
        str(version or ""),
    )

    if command_id is not None:
        result=result.replace(
            "{id}",
            str(command_id),
        )

    return result


def _api_request(
    host,
    method,
    port,
    path,
    auth_file,
    auth_element,
    auth_header,
    body=None,
):
    url="http://127.0.0.1:%s%s" % (
        port,
        path,
    )

    command=(
        "python3 - <<'PY'\n"
        + _request_script(
            method.upper(),
            url,
            auth_file,
            auth_element,
            auth_header,
            body,
        )
        + "\nPY"
    )

    raw=_run_remote(host,command)

    return json.loads(raw)


def _artifact_file(
    container,
    artifact,
    artifacts_config,
):
    path_field=artifacts_config.get("path_field")
    api_path=artifact.get(path_field)

    if not api_path:
        raise RuntimeError(
            "Backup artifact path is unavailable."
        )

    mapping=artifacts_config.get("path_mapping") or {}
    api_prefix=mapping.get("api_prefix")
    container_prefix=mapping.get("container_prefix")

    if not api_prefix or not container_prefix:
        raise RuntimeError(
            "Artifact path mapping is unavailable."
        )

    if not str(api_path).startswith(api_prefix):
        raise RuntimeError(
            "Artifact path does not match declared mapping."
        )

    relative=str(api_path)[len(api_prefix):].lstrip("/")

    container_path=(
        container_prefix.rstrip("/")
        + "/"
        + relative
    )

    return (
        api_path,
        container_path,
        _host_path(container,container_path),
    )


def _verify_artifact(
    host,
    host_path,
    verification,
):
    verification_type=(
        verification.get("type")
        if isinstance(verification,dict)
        else None
    )

    if verification_type!="zip":
        raise RuntimeError(
            "Unsupported artifact verification type."
        )

    command=(
        "python3 - <<'PY'\n"
        "import hashlib,json,os,zipfile\n"
        "p=" + repr(host_path) + "\n"
        "if not os.path.isfile(p):\n"
        "    raise SystemExit('Artifact file not found')\n"
        "size=os.path.getsize(p)\n"
        "if size<=0:\n"
        "    raise SystemExit('Artifact file is empty')\n"
        "with zipfile.ZipFile(p,'r') as archive:\n"
        "    bad=archive.testzip()\n"
        "    count=len(archive.infolist())\n"
        "if bad is not None:\n"
        "    raise SystemExit('ZIP verification failed: '+str(bad))\n"
        "if count<=0:\n"
        "    raise SystemExit('ZIP contains no entries')\n"
        "digest=hashlib.sha256()\n"
        "with open(p,'rb') as handle:\n"
        "    while True:\n"
        "        chunk=handle.read(1024*1024)\n"
        "        if not chunk:\n"
        "            break\n"
        "        digest.update(chunk)\n"
        "print(json.dumps({"
        "'size':size,"
        "'entries':count,"
        "'sha256':digest.hexdigest(),"
        "'verified':True"
        "}))\n"
        "PY"
    )

    return json.loads(
        _run_remote(host,command)
    )


def _run_http_api_backup(action,host,session_id):
    import time

    service,container=_container(action,host)

    authentication=action.get("authentication") or {}

    if authentication.get("type")!="xml_element":
        raise RuntimeError(
            "Unsupported HTTP authentication source."
        )

    auth_file=_host_path(
        container,
        authentication.get("file"),
    )
    auth_element=authentication.get("element")
    auth_header=authentication.get("header")

    if not auth_element or not auth_header:
        raise RuntimeError(
            "HTTP authentication configuration is incomplete."
        )

    port,_=_http_port(container)

    api=action.get("api") or {}
    version=api.get("version")

    create=api.get("create") or {}
    status_config=api.get("status") or {}
    artifacts_config=api.get("artifacts") or {}

    identity_field=artifacts_config.get("identity_field")

    if not identity_field:
        raise RuntimeError(
            "Artifact identity field is unavailable."
        )

    artifacts_path=_resolve_path(
        artifacts_config.get("path"),
        version,
    )

    before=_api_request(
        host,
        str(artifacts_config.get("method") or "GET"),
        port,
        artifacts_path,
        auth_file,
        auth_element,
        auth_header,
    )

    if not isinstance(before,list):
        raise RuntimeError(
            "Artifact endpoint did not return a list."
        )

    before_ids={
        item.get(identity_field)
        for item in before
        if isinstance(item,dict)
        and item.get(identity_field) is not None
    }

    create_path=_resolve_path(
        create.get("path"),
        version,
    )

    created=_api_request(
        host,
        str(create.get("method") or "POST"),
        port,
        create_path,
        auth_file,
        auth_element,
        auth_header,
        create.get("json"),
    )

    result_id_field=create.get("result_id")

    if not result_id_field:
        raise RuntimeError(
            "Backup command result id field is unavailable."
        )

    command_id=created.get(result_id_field)

    if command_id is None:
        raise RuntimeError(
            "Backup command returned no result id."
        )

    state_field=status_config.get("state_field")
    success_values={
        str(value).lower()
        for value in status_config.get("success_values",[])
    }
    failure_values={
        str(value).lower()
        for value in status_config.get("failure_values",[])
    }

    if not state_field or not success_values:
        raise RuntimeError(
            "Backup status configuration is incomplete."
        )

    deadline=time.time()+120

    while True:
        status_path=_resolve_path(
            status_config.get("path"),
            version,
            command_id,
        )

        status=_api_request(
            host,
            str(status_config.get("method") or "GET"),
            port,
            status_path,
            auth_file,
            auth_element,
            auth_header,
        )

        state=str(
            status.get(state_field) or ""
        ).lower()

        if state in success_values:
            break

        if state in failure_values:
            raise RuntimeError(
                "Backup command failed with state: %s"
                % state
            )

        if time.time()>=deadline:
            raise RuntimeError(
                "Backup command timed out."
            )

        time.sleep(2)

    after=_api_request(
        host,
        str(artifacts_config.get("method") or "GET"),
        port,
        artifacts_path,
        auth_file,
        auth_element,
        auth_header,
    )

    if not isinstance(after,list):
        raise RuntimeError(
            "Artifact endpoint did not return a list."
        )

    new_artifacts=[
        item
        for item in after
        if isinstance(item,dict)
        and item.get(identity_field) is not None
        and item.get(identity_field) not in before_ids
    ]

    if len(new_artifacts)!=1:
        raise RuntimeError(
            "Expected exactly one new backup artifact; found %d."
            % len(new_artifacts)
        )

    artifact=new_artifacts[0]

    api_path,container_path,host_path=_artifact_file(
        container,
        artifact,
        artifacts_config,
    )

    verification=_verify_artifact(
        host,
        host_path,
        artifacts_config.get("verification") or {},
    )

    size_field=artifacts_config.get("size_field")
    api_size=(
        artifact.get(size_field)
        if size_field
        else None
    )

    if api_size is not None:
        if int(api_size)!=int(verification["size"]):
            raise RuntimeError(
                "Artifact size does not match API metadata."
            )

    return {
        "type":"http_api_backup",
        "status":"VERIFIED",
        "verified":True,
        "service":service,
        "command_id":command_id,
        "artifact":{
            "id":artifact.get(identity_field),
            "name":artifact.get(
                artifacts_config.get("name_field")
            ),
            "api_path":api_path,
            "container_path":container_path,
            "host_path":host_path,
            "size":verification["size"],
            "entries":verification["entries"],
            "sha256":verification["sha256"],
        },
        "created_at":int(time.time()),
    }


run=_run_http_api_backup
