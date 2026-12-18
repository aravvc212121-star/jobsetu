from __future__ import annotations

import uvicorn


def main() -> None:
    """Start JobSetu local review UI bound strictly to 127.0.0.1."""
    uvicorn.run("admin.app:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
