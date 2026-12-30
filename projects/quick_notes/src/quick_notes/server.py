import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "quick_notes.app:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8001")),
        reload=os.getenv("RELOAD", "").strip().lower() in {"1", "true", "yes", "on"},
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
