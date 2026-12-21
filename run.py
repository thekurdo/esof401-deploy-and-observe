"""Entry point used by the Docker image.

log_config=None keeps uvicorn from installing its own text logging,
so its messages go through our JSON formatter too. The access log is off
because our middleware already writes one structured line per request.
"""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        log_config=None,
        access_log=False,
    )
