import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "pincode_lookup.app:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "").strip().lower() in {"1", "true", "yes", "on"},
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
