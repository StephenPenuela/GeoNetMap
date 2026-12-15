"""
Application entrypoint for launching the GeoNetMap Web Dashboard.
Usage:
    python run.py
"""

from geonetmap.app import create_app
from geonetmap.config import get_config


def main() -> None:
    cfg = get_config()
    app = create_app(cfg)
    print(f"GeoNetMap v1.0.0 running at http://{cfg.host}:{cfg.port}")
    app.run(host=cfg.host, port=cfg.port, debug=cfg.debug)


if __name__ == "__main__":
    main()
