# Durable QA approval

The in-process QABridge now reconstructs the latest deployment from the Deployer journal after restart. Explicit QA approval is persisted as a private, fsynced, write-once JSON record bound to project, target, operation ID and exact commit SHA. Approval requires the latest journal operation to be healthy. The bridge does not expose a network endpoint or authorize promotion to production. Real Docker CI remains manually opt-in.
