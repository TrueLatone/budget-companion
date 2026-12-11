"""One modest web process. Migrations and scheduled work run separately."""

import os

bind = f"0.0.0.0:{int(os.getenv('PORT', '8000'))}"
workers = 1
threads = 2
timeout = 30
graceful_timeout = 25
forwarded_allow_ips = ""
secure_scheme_headers = {}
