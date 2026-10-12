import shlex
import time

from app.app_secret_store import delete_app_secrets
from app.app_config_store import delete_app_config
from app.app_lifecycle_store import (
    mark_app_preserved,
    clear_app_lifecycle,
)

from app.install_executor import (
    changed,
    set_phase,
    stream_operation,
    _console_line,
)


PHASES=(
    ("verify","Verificació"),
    ("stop","Aturada"),
    ("storage","Dades persistents"),
    ("cleanup","Neteja"),
    ("refresh","Actualització URIester"),
)


def new_uninstall_progress():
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


def _complete_phase(session,phase_id,detail):
    set_phase(
        session,
        phase_id,
        "completed",
        detail,
    )


def _cancelled(session):
    return bool(session.get("cancel_requested"))


async def _finish_cancelled(session,on_change,detail):
    now=int(time.time())

    session["status"]="cancelled"
    session["cancelled_at"]=now
    session["completed_at"]=now
    session["updated_at"]=now
    session["error"]=None

    item=_phase(
        session,
        session.get("phase"),
    )

    if item and item.get("status")=="running":
        item["status"]="cancelled"
        item["detail"]=detail

    _console_line(
        session,
        "system",
        detail,
    )

    await on_change(session)


async def run_uninstall(
    session,
    context,
    on_change,
):
    try:
        session["status"]="running"
        session["updated_at"]=int(time.time())

        host=context["host"]
        app=context["app"]
        delete_storage=bool(
            context.get("delete_storage")
        )

        quoted=shlex.quote(app)
        wrapper=(
            "sudo -n "
            "/usr/local/sbin/controlcenter-install"
        )

        _console_line(
            session,
            "system",
            "Iniciant desinstal·lació URIester",
        )
        await changed(session,on_change)

        # La verificació és cancellable i no modifica res.
        await stream_operation(
            session,
            on_change,
            "verify",
            "Verificant propietat URIester",
            host,
            f"{wrapper} is-managed {quoted}",
            30,
            cancellable=True,
        )

        _complete_phase(
            session,
            "verify",
            "Aplicació gestionada per URIester",
        )
        await changed(session,on_change)

        if _cancelled(session):
            await _finish_cancelled(
                session,
                on_change,
                "Desinstal·lació cancel·lada abans de fer canvis",
            )
            return

        # Down elimina containers i xarxes Compose, però conserva
        # tant el projecte com les dades persistents.
        session["cancel_allowed"]=False
        await changed(session,on_change)

        await stream_operation(
            session,
            on_change,
            "stop",
            "Aturant i retirant serveis",
            host,
            f"{wrapper} down {quoted}",
            180,
            cancellable=False,
        )

        _complete_phase(
            session,
            "stop",
            "Serveis retirats",
        )
        await changed(session,on_change)

        if _cancelled(session):
            await _finish_cancelled(
                session,
                on_change,
                "Desinstal·lació cancel·lada · projecte i dades conservats",
            )
            return

        if delete_storage:
            # A partir d'aquí no interrompem l'operació destructiva
            # a mig camí. El wrapper torna a verificar URIester ownership.
            await stream_operation(
                session,
                on_change,
                "storage",
                "Eliminant dades persistents",
                host,
                f"{wrapper} delete-storage {quoted}",
                300,
                cancellable=False,
            )

            delete_app_secrets(
                context["host"]["ct"],
                app,
            )
            delete_app_config(
                context["host"]["ct"],
                app,
            )
            clear_app_lifecycle(
                context["host"]["ct"],
                app,
            )

            _complete_phase(
                session,
                "storage",
                "Dades persistents i secrets eliminats",
            )
        else:
            mark_app_preserved(
                context["host"]["ct"],
                app,
            )
            set_phase(
                session,
                "storage",
                "completed",
                "Dades persistents conservades",
            )

        await changed(session,on_change)

        # cleanup-project elimina compose + marker + directori projecte.
        # No és cancellable perquè deixar-lo a mitges seria ambigu.
        await stream_operation(
            session,
            on_change,
            "cleanup",
            "Eliminant projecte URIester",
            host,
            f"{wrapper} cleanup-project {quoted}",
            60,
            cancellable=False,
        )

        _complete_phase(
            session,
            "cleanup",
            "Projecte eliminat",
        )
        await changed(session,on_change)

        set_phase(
            session,
            "refresh",
            "running",
            "Actualitzant inventari URIester",
        )
        await changed(session,on_change)

        refresh_function=context.get("refresh_function")
        if refresh_function:
            await refresh_function(host)

        _complete_phase(
            session,
            "refresh",
            "Inventari URIester actualitzat",
        )
        await changed(session,on_change)

        now=int(time.time())

        session["status"]="completed"
        session["phase"]="completed"
        session["completed_at"]=now
        session["updated_at"]=now

        _console_line(
            session,
            "system",
            (
                "Desinstal·lació completada · dades eliminades"
                if delete_storage
                else
                "Desinstal·lació completada · dades persistents conservades"
            ),
        )

        await on_change(session)

    except Exception as exc:
        now=int(time.time())

        if _cancelled(session):
            session["status"]="cancelled"
            session["error"]=None
            session["cancelled_at"]=now
            session["completed_at"]=now

            item=_phase(
                session,
                session.get("phase"),
            )

            if item:
                item["status"]="cancelled"
                item["detail"]="Desinstal·lació cancel·lada"

            _console_line(
                session,
                "system",
                "Desinstal·lació cancel·lada · dades persistents conservades",
            )
        else:
            session["status"]="failed"
            session["error"]=str(exc)

            item=_phase(
                session,
                session.get("phase"),
            )

            if item:
                item["status"]="failed"
                item["detail"]="La fase ha fallat"

            _console_line(
                session,
                "error",
                str(exc),
            )

        session["updated_at"]=now
        await on_change(session)

    finally:
        context.clear()
