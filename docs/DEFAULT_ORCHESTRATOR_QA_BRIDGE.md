# QA bridge prototype

QABridge connects an explicitly authorized disposable Deployer operation to a status readout and manual QA approval matched to the operation ID and SHA. It is in-process only: no durable approval store, webhook, production promotion, API endpoint or remote host actions. The full Docker integration job is now optional via workflow_dispatch input run_docker_integration=true; lightweight checks still run on QA pushes.
