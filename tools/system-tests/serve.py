"""Run a loopback-only Flask fixture and flush coverage on shutdown."""

import argparse
import os
from pathlib import Path
import signal
import sys
from threading import Thread

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ.pop("DATABASE_URL", None)

from flask import abort, jsonify, request, send_file

from system_coverage import instrument_requests, start


def install_instrumented_scripts(app, directory):
    scripts = {"/static/js/" + file.name: file for file in directory.glob("*.js")}

    @app.before_request
    def instrumented_script():
        if request.method in ("GET", "HEAD") and request.path in scripts:
            return send_file(scripts[request.path], mimetype="text/javascript", max_age=0)


def install_shutdown(server, token):
    from app.extensions import csrf

    @server.app.post("/__test__/stop")
    @csrf.exempt
    def stop():
        if request.remote_addr != "127.0.0.1" or request.headers.get("X-PA5-Token") != token:
            abort(404)
        Thread(target=server.shutdown, daemon=True).start()
        return jsonify(stopping=True)


def terminate(_signum, _frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("core", "recommendations"))
    parser.add_argument("--ready", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--javascript", required=True, type=Path)
    args = parser.parse_args()
    cov = start(args.output, args.mode)
    token = os.environ["PA5_TEST_TOKEN"]
    signal.signal(signal.SIGTERM, terminate)
    try:
        if args.mode == "core":
            from fixture import create_server
            server = create_server(args.ready, token, cov,
                                   lambda app: install_instrumented_scripts(app, args.javascript))
            install_shutdown(server, token)
        else:
            from tools.recommendations.server_fixture import create_server
            server = create_server(args.ready.parent, cov, token)
            install_instrumented_scripts(server.app, args.javascript)
        server.app = instrument_requests(server.app, cov)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if "server" in locals():
            server.server_close()
        cov.stop()
        cov.save()


if __name__ == "__main__":
    main()
