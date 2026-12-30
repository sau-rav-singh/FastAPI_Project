import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "skeleton_project.app:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=True,
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
