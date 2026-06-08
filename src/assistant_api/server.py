from __future__ import annotations

import uvicorn

from assistant_api.app import create_app
from assistant_core.settings import load_settings


def main() -> None:
    settings = load_settings()
    uvicorn.run(
        "assistant_api.app:create_app",
        factory=True,
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
