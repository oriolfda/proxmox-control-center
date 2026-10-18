from app.main import app

# Register PCC self-update routes without coupling the large application module
# to the privileged updater transport.
from app.pcc_self_update import register_self_update_routes

register_self_update_routes(app)
