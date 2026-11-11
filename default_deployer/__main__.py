"""Safe CLI: configuration checks and read-only plans only."""
import argparse
import json
import sys
from .core import ConfigError, load_config, plan
from .prepare import PreparationError, prepare
from .deployment import DeploymentError, preflight
from .compose_check import check_compose

def main(argv=None):
    parser = argparse.ArgumentParser(prog="default-deployer")
    parser.add_argument("--config", required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("check-config")
    commands.add_parser("status")
    p = commands.add_parser("plan")
    p.add_argument("project")
    p.add_argument("target")
    p.add_argument("commit")
    p = commands.add_parser("prepare")
    p.add_argument("project")
    p.add_argument("target")
    p.add_argument("commit")
    p.add_argument("--state-root", required=True)
    p.add_argument("--execute", action="store_true", help="Explicitly authorize source preparation")
    p = commands.add_parser("deploy-preflight")
    p.add_argument("project")
    p.add_argument("target")
    p.add_argument("commit")
    p.add_argument("--state-root", required=True)
    p = commands.add_parser("compose-check")
    p.add_argument("project")
    p.add_argument("target")
    p.add_argument("commit")
    p.add_argument("--state-root", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "compose-check":
            result = check_compose(args.config, args.state_root, args.project, args.target, args.commit)
        elif args.action == "deploy-preflight":
            result = preflight(args.config, args.state_root, args.project, args.target, args.commit)
        elif args.action == "prepare":
            result = prepare(args.config, args.state_root, args.project, args.target, args.commit,
                             execute=args.execute)
        elif args.action == "plan":
            result = plan(args.config, args.project, args.target, args.commit)
        else:
            targets, projects = load_config(args.config)
            result = {"ok": True, "engine": "default-deployer", "contract": "1",
                      "execution_available": False, "targets": len(targets), "projects": len(projects)}
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ConfigError, PreparationError, DeploymentError, OSError, ValueError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 65

if __name__ == "__main__":
    raise SystemExit(main())
