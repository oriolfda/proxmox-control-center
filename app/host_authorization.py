READ_OPERATIONS = frozenset({"inventory", "status", "logs"})
LIMITED_LIFECYCLE_OPERATIONS = frozenset({"start", "stop", "restart"})
MANAGED_OPERATIONS = frozenset({
    *READ_OPERATIONS,
    *LIMITED_LIFECYCLE_OPERATIONS,
    "install",
    "update",
    "uninstall",
    "prepare_host",
})


class HostOperationDeniedError(RuntimeError):
    def __init__(self, decision):
        self.decision = dict(decision)
        super().__init__(self.decision["reason"])


def _reason(host, operation):
    policy = host.policy
    if policy.reason:
        return policy.reason
    if policy.mode == "readonly":
        return f"La policy readonly no permet l'operació {operation}."
    if policy.mode == "limited":
        return f"La policy limited no autoritza l'operació {operation}."
    return f"La policy managed no pot executar l'operació {operation}."


def authorize_host_operation(host, operation):
    operation = str(operation or "").strip().lower()
    if operation not in MANAGED_OPERATIONS:
        raise ValueError(f"Unknown host operation: {operation}")

    if host is None:
        return {
            "allowed": False,
            "operation": operation,
            "policy": None,
            "reason": "El host no existeix a la configuració autoritativa.",
        }

    policy = host.policy
    allowed = False

    if operation in READ_OPERATIONS:
        allowed = True
    elif policy.mode == "managed":
        allowed = True
    elif (
        policy.mode == "limited"
        and operation in LIMITED_LIFECYCLE_OPERATIONS
        and operation in policy.allowed_operations
    ):
        allowed = True

    if operation == "install" and not host.install_placement_allowed:
        allowed = False

    return {
        "allowed": allowed,
        "operation": operation,
        "policy": policy.mode,
        "reason": None if allowed else _reason(host, operation),
    }


def assert_host_operation(host, operation):
    decision = authorize_host_operation(host, operation)
    if not decision["allowed"]:
        raise HostOperationDeniedError(decision)
    return decision


def host_authorization_summary(host):
    return {
        operation: authorize_host_operation(host, operation)
        for operation in sorted(MANAGED_OPERATIONS)
    }
