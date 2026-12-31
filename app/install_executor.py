import asyncio
import copy
import secrets
import shlex
import string
import time

import yaml

from app.install_sessions import save_diagnostic
from app.remote import run as remote_run
from app.remote import stream as remote_stream
from app.app_secret_store import (
    load_app_secrets,
    save_app_secrets,
    delete_app_secrets,
    app_secrets_exist,
)


PHASES=(
    ("prepare","Preparació"),
    ("secrets","Secrets"),
    ("storage","Emmagatzematge"),
    ("render","Configuració Docker"),
    ("deploy","Desplegament"),
    ("validate","Validació"),
    ("register","Registre"),
    ("refresh","Actualització URIester"),
)


def new_progress():
    return [
        {
            "id":phase_id,
            "label":label,
            "status":"pending",
            "detail":None,
            "started_at":None,
            "updated_at":None,
            "elapsed_seconds":0,
        }
        for phase_id,label in PHASES
    ]


def _phase(session,phase_id):
    return next(
        (
            item
            for item in session.get("progress") or []
            if item.get("id")==phase_id
        ),
        None,
    )


def set_phase(session,phase_id,status,detail=None):
    now=int(time.time())
    item=_phase(session,phase_id)

    if not item:
        raise RuntimeError(
            f"Install phase is unavailable: {phase_id}"
        )

    if status=="running" and not item.get("started_at"):
        item["started_at"]=now

    item["status"]=status
    item["detail"]=detail
    item["updated_at"]=now

    if item.get("started_at"):
        item["elapsed_seconds"]=max(
            0,
            now-int(item["started_at"]),
        )

    session["phase"]=phase_id
    session["updated_at"]=now


async def changed(session,on_change):
    now=int(time.time())
    session["updated_at"]=now

    item=_phase(session,session.get("phase"))
    if item and item.get("started_at"):
        item["updated_at"]=now
        item["elapsed_seconds"]=max(
            0,
            now-int(item["started_at"]),
        )

    await on_change(session)


CONSOLE_MAX_LINES=1000


import contextvars


_console_redactions=contextvars.ContextVar(
    "install_console_redactions",
    default=(),
)


def _private_strings(value):
    found=[]

    if isinstance(value,dict):
        for item in value.values():
            found.extend(_private_strings(item))

    elif isinstance(value,(list,tuple,set)):
        for item in value:
            found.extend(_private_strings(item))

    elif value is not None:
        text=str(value)

        if len(text)>=4:
            found.append(text)

    return found


def _add_console_redaction(value):
    current=list(_console_redactions.get())

    for secret in _private_strings(value):
        if secret not in current:
            current.append(secret)

    _console_redactions.set(tuple(current))


def _sanitize_console_text(text):
    text=str(text or "")

    for secret in sorted(
        _console_redactions.get(),
        key=len,
        reverse=True,
    ):
        if secret:
            text=text.replace(secret,"[PROTEGIT]")

    for prefix in ("PRIVATE=","PUBLIC="):
        if prefix in text:
            before,_,_=text.partition(prefix)
            text=before+prefix+"[PROTEGIT]"

    return text


def _console_line(session,kind,text):
    text=_sanitize_console_text(text).rstrip()
    if not text:
        return

    console=session.setdefault("console",[])
    console.append({
        "ts":int(time.time()),
        "kind":kind,
        "text":text,
    })

    if len(console)>CONSOLE_MAX_LINES:
        del console[:-CONSOLE_MAX_LINES]


def _console_command(session,command,input_text=None):
    visible=str(command)

    if input_text is not None:
        visible+=" <stdin protegit>"

    _console_line(session,"command","$ "+visible)


async def stream_operation(
    session,
    on_change,
    phase_id,
    detail,
    host,
    command,
    timeout=900,
    input_text=None,
    cancellable=True,
):
    set_phase(session,phase_id,"running",detail)
    _console_command(session,command,input_text)
    await changed(session,on_change)

    pending=[]

    def on_output(line):
        pending.append(str(line))

    def cancel_check():
        return (
            cancellable
            and bool(session.get("cancel_requested"))
        )

    task=asyncio.create_task(
        asyncio.to_thread(
            remote_stream,
            host,
            command,
            timeout,
            input_text,
            on_output,
            cancel_check,
        )
    )

    while not task.done():
        while pending:
            _console_line(session,"output",pending.pop(0))

        try:
            await asyncio.wait_for(
                asyncio.shield(task),
                timeout=0.5,
            )
        except asyncio.TimeoutError:
            await changed(session,on_change)

    while pending:
        _console_line(session,"output",pending.pop(0))

    try:
        result=await task
    except Exception as exc:
        if session.get("cancel_requested"):
            _console_line(
                session,
                "system",
                "Operació interrompuda per cancel·lació.",
            )
        else:
            _console_line(
                session,
                "error",
                str(exc),
            )
        await changed(session,on_change)
        raise

    _console_line(session,"system","✓ Comanda completada")
    await changed(session,on_change)
    return result


async def long_operation(
    session,
    on_change,
    phase_id,
    detail,
    function,
    *args,
):
    set_phase(session,phase_id,"running",detail)
    await changed(session,on_change)

    task=asyncio.create_task(
        asyncio.to_thread(function,*args)
    )

    while not task.done():
        try:
            await asyncio.wait_for(
                asyncio.shield(task),
                timeout=2,
            )
        except asyncio.TimeoutError:
            await changed(session,on_change)

    return await task


def _classify_services(compose):
    service_defs=(compose or {}).get("services") or {}
    completed_dependencies=set()

    for service_def in service_defs.values():
        depends_on=(service_def or {}).get("depends_on") or {}

        if not isinstance(depends_on,dict):
            continue

        for dependency,metadata in depends_on.items():
            if (
                isinstance(metadata,dict)
                and metadata.get("condition")
                =="service_completed_successfully"
            ):
                completed_dependencies.add(str(dependency))

    runtime=[]
    deploy_only=[]

    for name,service_def in service_defs.items():
        service_def=service_def or {}
        restart=str(service_def.get("restart") or "").lower()

        is_completed_dependency=(
            str(name) in completed_dependencies
        )

        is_completion_job=(
            restart=="no"
            or restart.startswith("on-failure")
        )

        if is_completed_dependency and is_completion_job:
            deploy_only.append(str(name))
        else:
            runtime.append(str(name))

    return {
        "runtime":runtime,
        "deploy_only":deploy_only,
    }


def _set_path(values,path,value):
    current=values
    parts=str(path).split(".")

    for part in parts[:-1]:
        child=current.get(part)

        if not isinstance(child,dict):
            child={}
            current[part]=child

        current=child

    current[parts[-1]]=value


def _random_secret(length=48):
    alphabet=string.ascii_letters+string.digits+"-_"
    return "".join(
        secrets.choice(alphabet)
        for _ in range(length)
    )


def _host_for_target(target,hosts):
    vmid=int(target.get("vmid"))

    host=next(
        (
            item
            for item in hosts
            if int(item.get("ct",-1))==vmid
        ),
        None,
    )

    if not host:
        raise RuntimeError(
            f"Target host CT{vmid} is unavailable."
        )

    if host.get("protected"):
        raise RuntimeError(
            f"Target host CT{vmid} is protected."
        )

    return host


async def prepare_app_secrets(
    session,
    on_change,
    manifest,
    render_values,
    target,
    app,
    host,
    private_values,
    secret_policy="reuse",
):
    generated=[]
    generated_pairs={}

    if secret_policy=="reset":
        stored_secrets={}
    else:
        stored_secrets=load_app_secrets(
            target["vmid"],
            app,
        )

    secrets_changed=False

    secret_items=manifest.get("secrets") or []
    rsa_pairs={}

    for item in secret_items:
        if item.get("strategy")!="rsa_jwk_pair":
            continue

        pair_id=str(item.get("pair_id") or "").strip()
        pair_role=str(item.get("pair_role") or "").strip()
        path=item.get("path")

        if pair_id and pair_role in ("private","public") and path:
            rsa_pairs.setdefault(pair_id,{})[pair_role]=path

    for pair_id,pair_paths in rsa_pairs.items():
        private_path=pair_paths.get("private")
        public_path=pair_paths.get("public")

        if not private_path or not public_path:
            continue

        if (
            private_path in stored_secrets
            and public_path in stored_secrets
        ):
            generated_pairs[pair_id]={
                "private":stored_secrets[private_path],
                "public":stored_secrets[public_path],
            }

    for item in secret_items:
        path=item.get("path")
        strategy=item.get("strategy")

        if not path:
            continue

        if strategy!="rsa_jwk_pair" and path in stored_secrets:
            value=stored_secrets[path]
            _add_console_redaction(value)
            _set_path(render_values,path,value)
            generated.append(path)
            continue

        if strategy=="random":
            value=_random_secret(48)

        elif strategy=="random_fixed_length":
            length=int(item.get("length") or 0)

            if length<1:
                raise RuntimeError(
                    f"Invalid secret length: {path}"
                )

            value=_random_secret(length)

        elif strategy=="rsa_jwk_pair":
            pair_id=str(item.get("pair_id") or "").strip()
            pair_role=str(item.get("pair_role") or "").strip()

            if not pair_id or pair_role not in ("private","public"):
                raise RuntimeError(
                    f"Invalid RSA JWK pair metadata: {path}"
                )

            if pair_id not in generated_pairs:
                output=await long_operation(
                    session,
                    on_change,
                    "secrets",
                    "Generant parella criptogràfica RSA/JWK",
                    remote_run,
                    host,
                    "sudo -n /usr/local/sbin/controlcenter-install "
                    f"generate-rsa-jwk {shlex.quote(app)}",
                    30,
                )

                pair={}

                for line in str(output or "").splitlines():
                    if line.startswith("PRIVATE="):
                        pair["private"]=line[len("PRIVATE="):].strip()
                    elif line.startswith("PUBLIC="):
                        pair["public"]=line[len("PUBLIC="):].strip()

                if not pair.get("private") or not pair.get("public"):
                    raise RuntimeError(
                        "RSA JWK pair generation returned "
                        "an invalid result."
                    )

                generated_pairs[pair_id]=pair

                pair_paths=rsa_pairs.get(pair_id) or {}
                private_path=pair_paths.get("private")
                public_path=pair_paths.get("public")

                if private_path and public_path:
                    stored_secrets[private_path]=pair["private"]
                    stored_secrets[public_path]=pair["public"]
                    secrets_changed=True

            value=generated_pairs[pair_id][pair_role]

        elif strategy=="semantic":
            value=private_values.get(path)

            if not value:
                raise RuntimeError(
                    f"Semantic secret is unresolved: {path}"
                )

        else:
            raise RuntimeError(
                f"Unsupported secret strategy: {strategy}"
            )

        _add_console_redaction(value)
        _set_path(render_values,path,value)
        stored_secrets[path]=value
        secrets_changed=True
        generated.append(path)

    if secrets_changed:
        save_app_secrets(
            target["vmid"],
            app,
            stored_secrets,
        )

    return generated


async def run_install(session,context,on_change):
    redaction_token=_console_redactions.set(())

    _add_console_redaction(
        context.get("private_values") or {}
    )

    try:
        session["status"]="running"
        await changed(session,on_change)

        manifest=context["manifest"]
        render_values=copy.deepcopy(context["render_values"])
        render_function=context["render_function"]
        bundle_loader=context["bundle_loader"]
        app_entry=context["app_entry"]
        hosts=context["hosts"]

        app=manifest["app"]["catalog_name"]
        target=manifest["target"]
        host=_host_for_target(target,hosts)

        pre_state_output=await asyncio.to_thread(
            remote_run,
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"state {shlex.quote(app)}",
            30,
        )

        pre_state={}

        for line in str(pre_state_output or "").splitlines():
            key,separator,value=line.partition("=")
            if separator:
                pre_state[key.strip()]=value.strip().lower()

        transaction=context.setdefault("install_transaction",{})
        transaction["project_preexisting"]=(
            pre_state.get("PROJECT_EXISTS")=="yes"
        )
        transaction["storage_preexisting"]=(
            pre_state.get("STORAGE_EXISTS")=="yes"
        )
        transaction["secrets_preexisting"]=app_secrets_exist(
            target["vmid"],
            app,
        )
        transaction["secrets_before"]=copy.deepcopy(
            load_app_secrets(target["vmid"],app)
        )

        from app.app_config_store import (
            app_config_exists,
            load_app_config,
        )

        transaction["config_preexisting"]=app_config_exists(
            target["vmid"],
            app,
        )
        transaction["config_before"]=copy.deepcopy(
            load_app_config(target["vmid"],app)
        )

        set_phase(
            session,
            "prepare",
            "running",
            "Descarregant i validant el catàleg",
        )
        await changed(session,on_change)

        bundle_task=asyncio.create_task(
            bundle_loader(app_entry)
        )

        while not bundle_task.done():
            try:
                await asyncio.wait_for(
                    asyncio.shield(bundle_task),
                    timeout=2,
                )
            except asyncio.TimeoutError:
                await changed(session,on_change)

        bundle=await bundle_task

        set_phase(
            session,
            "prepare",
            "running",
            "Validant la configuració de l'aplicació",
        )
        await changed(session,on_change)

        preliminary=await render_function(
            bundle,
            render_values,
        )

        manifest["app"]["renderer_library"]=preliminary.get(
            "library"
        )
        manifest["render"]={
            "validated":True,
            "services":preliminary.get("services") or [],
        }

        await stream_operation(
            session,
            on_change,
            "prepare",
            f"Preparant CT{target['vmid']}",
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"prepare {shlex.quote(app)}",
            30,
        )

        set_phase(
            session,
            "prepare",
            "completed",
            f"Catàleg validat · CT{target['vmid']} preparat",
        )
        await changed(session,on_change)

        set_phase(
            session,
            "secrets",
            "running",
            "Preparant secrets",
        )
        await changed(session,on_change)

        generated=await prepare_app_secrets(
            session,
            on_change,
            manifest,
            render_values,
            target,
            app,
            host,
            context.get("private_values") or {},
            context.get("secret_policy") or "reuse",
        )

        set_phase(
            session,
            "secrets",
            "completed",
            f"{len(generated)} secrets preparats",
        )
        await changed(session,on_change)

        set_phase(
            session,
            "storage",
            "running",
            "Preparant emmagatzematge persistent",
        )
        await changed(session,on_change)

        rendered=await render_function(
            bundle,
            render_values,
        )

        compose=rendered.get("compose")

        if not isinstance(compose,dict):
            raise RuntimeError(
                "Renderer did not return a Compose object."
            )

        from app.install_storage_policy import private_mount_images
        deferred_mounts = {}
        storage_items=manifest.get("storage") or []

        for index,item in enumerate(storage_items,1):
            host_path=str(item.get("host_path") or "")
            storage_root=str(
                target.get("managed_storage_root") or ""
            ).rstrip("/")

            expected_prefix=f"{storage_root}/{app}/"

            if (
                not storage_root
                or not host_path.startswith(expected_prefix)
            ):
                raise RuntimeError(
                    "Managed storage path is outside "
                    f"application root: {host_path}"
                )

            relative=host_path[len(expected_prefix):]
            if not transaction["storage_preexisting"]:
                images = private_mount_images(compose, host_path)
                if images is not None:
                    deferred_mounts[relative] = images
                    continue

            await stream_operation(
                session,
                on_change,
                "storage",
                (
                    "Creant volum "
                    f"{index}/{len(storage_items)} · {relative}"
                ),
                host,
                "sudo -n /usr/local/sbin/controlcenter-install "
                f"mkdir-storage {shlex.quote(app)} "
                f"{shlex.quote(relative)}",
                30,
            )

        set_phase(
            session,
            "storage",
            "completed",
            f"{len(storage_items) - len(deferred_mounts)} volums preparats",
        )
        await changed(session,on_change)

        set_phase(
            session,
            "render",
            "running",
            "Generant Docker Compose",
        )
        await changed(session,on_change)

        compose_text=yaml.safe_dump(
            compose,
            sort_keys=False,
            allow_unicode=True,
        )

        services=rendered.get("services") or []

        if not services:
            raise RuntimeError(
                "Rendered Compose contains no services."
            )

        service_classes=_classify_services(compose)
        runtime_services=service_classes["runtime"]
        deploy_only_services=service_classes["deploy_only"]

        if not runtime_services:
            raise RuntimeError(
                "Rendered Compose contains no runtime services."
            )

        manifest["render"]["runtime_services"]=runtime_services
        manifest["render"]["deploy_only_services"]=deploy_only_services

        set_phase(
            session,
            "render",
            "completed",
            f"{len(services)} serveis generats",
        )
        await changed(session,on_change)

        await stream_operation(
            session,
            on_change,
            "deploy",
            "Publicant Docker Compose",
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"install-compose {shlex.quote(app)}",
            60,
            compose_text,
        )

        compose_file=f"/opt/{app}/compose.yml"
        service_args=" ".join(
            shlex.quote(service)
            for service in services
        )

        await stream_operation(
            session,
            on_change,
            "deploy",
            "Descarregant imatges Docker",
            host,
            "sudo -n /usr/local/sbin/controlcenter-compose "
            f"pull {shlex.quote(compose_file)} {service_args}",
            900,
        )

        # Image defaults are knowable locally only after the pull.
        for relative, images in deferred_mounts.items():
            args = shlex.join([app, relative, "private-if-root", *images])
            await stream_operation(
                session, on_change, "deploy",
                f"Creant volum {relative}", host,
                "sudo -n /usr/local/sbin/controlcenter-install "
                f"mkdir-storage {args}", 30,
            )

        await stream_operation(
            session,
            on_change,
            "deploy",
            f"Arrencant {len(services)} serveis",
            host,
            "sudo -n /usr/local/sbin/controlcenter-compose "
            f"up {shlex.quote(compose_file)} {service_args}",
            300,
        )

        set_phase(
            session,
            "deploy",
            "completed",
            f"{len(services)} serveis desplegats",
        )
        await changed(session,on_change)

        set_phase(
            session,
            "validate",
            "running",
            "Validant Docker Compose",
        )
        await changed(session,on_change)

        await stream_operation(
            session,
            on_change,
            "validate",
            "Validant Docker Compose",
            host,
            "sudo -n /usr/local/sbin/controlcenter-compose "
            f"config-quiet {shlex.quote(compose_file)}",
            30,
        )

        # Only long-running runtime services must still be running here.
        # One-shot/init services are expected to exit successfully during
        # deployment and are classified separately as deploy_only above.
        for index,service in enumerate(runtime_services,1):
            await stream_operation(
                session,
                on_change,
                "validate",
                (
                    f"Comprovant servei {index}/{len(runtime_services)} "
                    f"· {service}"
                ),
                host,
                "sudo -n /usr/local/sbin/controlcenter-install "
                f"validate-service {shlex.quote(app)} "
                f"{shlex.quote(service)}",
                30,
            )

        set_phase(
            session,
            "validate",
            "completed",
            (
                f"{len(runtime_services)} serveis runtime validats"
                + (
                    f" · {len(deploy_only_services)} serveis de desplegament completats"
                    if deploy_only_services
                    else ""
                )
            ),
        )
        await changed(session,on_change)

        set_phase(
            session,
            "register",
            "running",
            "Registrant instal·lació",
        )
        await changed(session,on_change)

        session["installed_app"]={
            "catalog_name":app,
            "train":manifest["app"].get("train"),
            "version":manifest["app"].get("version"),
            "vmid":target.get("vmid"),
            "compose_file":compose_file,
            "services":runtime_services,
            "runtime_services":runtime_services,
            "deploy_only_services":deploy_only_services,
        }

        set_phase(
            session,
            "register",
            "completed",
            "Instal·lació registrada",
        )
        await changed(session,on_change)

        set_phase(
            session,
            "refresh",
            "running",
            "Actualitzant inventari URIester",
        )
        await changed(session,on_change)

        refresh_host=context.get("refresh_host")
        if not refresh_host:
            raise RuntimeError(
                "URIester inventory refresh is unavailable."
            )

        await refresh_host(host)

        set_phase(
            session,
            "refresh",
            "completed",
            "Inventari URIester actualitzat",
        )
        await changed(session,on_change)

        from app.app_config_store import save_app_config

        save_app_config(
            target["vmid"],
            app,
            context.get("persisted_config") or {},
        )

        session["status"]="completed"
        session["phase"]="completed"
        session["completed_at"]=int(time.time())
        session["updated_at"]=session["completed_at"]
        await on_change(session)

    except Exception as exc:
        cancelled=bool(session.get("cancel_requested"))
        original_error=str(exc)

        if not cancelled:
            _console_line(
                session,
                "error",
                "ERROR ORIGINAL · "+original_error,
            )
            await changed(session,on_change)

        if cancelled:
            session["status"]="cancelling"
            _console_line(
                session,
                "system",
                "Cancel·lació sol·licitada · iniciant rollback segur",
            )
            await changed(session,on_change)

        try:
            manifest=context.get("manifest") or {}
            target=manifest.get("target") or {}
            app_info=manifest.get("app") or {}
            app=app_info.get("catalog_name")

            if app and target:
                host=_host_for_target(
                    target,
                    context.get("hosts") or [],
                )

                try:
                    diagnostic=await asyncio.to_thread(
                        remote_run,
                        host,
                        "sudo -n /usr/local/sbin/controlcenter-install "
                        f"diagnose {shlex.quote(app)}",
                        60,
                    )

                    if diagnostic:
                        diagnostic=_sanitize_console_text(
                            diagnostic[-12000:]
                        )
                        session["diagnostic"]=diagnostic
                        save_diagnostic(
                            session["id"],
                            diagnostic,
                        )

                except Exception as diagnostic_exc:
                    session["diagnostic"]=(
                        "No s'ha pogut obtenir el diagnòstic: "
                        + str(diagnostic_exc)
                    )

                set_phase(
                    session,
                    session.get("phase"),
                    "running",
                    "Error detectat · executant rollback",
                )
                await changed(session,on_change)

                await stream_operation(
                    session,
                    on_change,
                    session.get("phase"),
                    "Rollback · aturant serveis",
                    host,
                    "sudo -n /usr/local/sbin/controlcenter-install "
                    f"down {shlex.quote(app)}",
                    120,
                    cancellable=False,
                )

                transaction=context.get("install_transaction") or {}

                if not transaction.get("storage_preexisting",True):
                    await stream_operation(
                        session,
                        on_change,
                        session.get("phase"),
                        "Rollback · eliminant dades creades per la instal·lació",
                        host,
                        "sudo -n /usr/local/sbin/controlcenter-install "
                        f"delete-storage {shlex.quote(app)}",
                        60,
                        cancellable=False,
                    )

                await stream_operation(
                    session,
                    on_change,
                    session.get("phase"),
                    "Rollback · eliminant projecte temporal",
                    host,
                    "sudo -n /usr/local/sbin/controlcenter-install "
                    f"cleanup-project {shlex.quote(app)}",
                    30,
                    cancellable=False,
                )

                if transaction.get("secrets_preexisting"):
                    save_app_secrets(
                        target["vmid"],
                        app,
                        transaction.get("secrets_before") or {},
                    )
                    _console_line(
                        session,
                        "system",
                        "Rollback · secrets previs restaurats",
                    )
                else:
                    delete_app_secrets(
                        target["vmid"],
                        app,
                    )
                    _console_line(
                        session,
                        "system",
                        "Rollback · secrets creats eliminats",
                    )

                from app.app_config_store import (
                    save_app_config,
                    delete_app_config,
                )

                if transaction.get("config_preexisting"):
                    save_app_config(
                        target["vmid"],
                        app,
                        transaction.get("config_before") or {},
                    )
                    _console_line(
                        session,
                        "system",
                        "Rollback · configuració prèvia restaurada",
                    )
                else:
                    delete_app_config(
                        target["vmid"],
                        app,
                    )
                    _console_line(
                        session,
                        "system",
                        "Rollback · configuració creada eliminada",
                    )

                await changed(session,on_change)

        except Exception as rollback_exc:
            original_error+=(
                f" · Rollback incomplet: {rollback_exc}"
            )

        now=int(time.time())

        if cancelled:
            session["status"]="cancelled"
            session["error"]=None
            session["cancelled_at"]=now
            session["completed_at"]=now
            session["updated_at"]=now

            item=_phase(
                session,
                session.get("phase"),
            )

            if item:
                item["status"]="cancelled"
                item["detail"]="Instal·lació cancel·lada"

            _console_line(
                session,
                "system",
                "Instal·lació cancel·lada · rollback completat",
            )
        else:
            session["status"]="failed"
            session["error"]=original_error
            session["updated_at"]=now

            item=_phase(
                session,
                session.get("phase"),
            )

            if item:
                item["status"]="failed"
                item["detail"]="La fase ha fallat"

        await on_change(session)

    finally:
        context.clear()
        _console_redactions.reset(redaction_token)
