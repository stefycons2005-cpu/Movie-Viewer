import os

import uvicorn

from moviesphere.core.config import load_environment


if __name__ == "__main__":
    load_environment()
    port = int(os.getenv("PORT", "8081"))
    uvicorn.run("moviesphere.app:app", host="0.0.0.0", port=port, reload=True)
