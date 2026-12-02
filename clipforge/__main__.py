from __future__ import annotations

import os
import sys
import threading
import webbrowser


def serve(argv: list[str]) -> int:
    import uvicorn

    from .web.app import app

    port = 8000
    for arg in argv:
        if arg.isdigit():
            port = int(arg)

    if "--no-open" not in argv and os.environ.get("CLIPFORGE_NO_BROWSER") != "1":
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()

    print(f"ClipForge running at http://127.0.0.1:{port}  (Ctrl+C to stop)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if argv and argv[0] == "serve":
        return serve(argv[1:])

    from .cli import main as cli_main

    return cli_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
