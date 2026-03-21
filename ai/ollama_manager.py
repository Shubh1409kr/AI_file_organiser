"""
ollama_manager.py
Utility to start and stop the Ollama server process from Python.
The application controls Ollama's lifecycle — no autostart required.
"""

import subprocess
import time
import httpx
import logging

logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434"
STARTUP_TIMEOUT = 15  # seconds to wait for server to become ready


def is_running() -> bool:
    """Return True if the Ollama server is already up and responding."""
    try:
        response = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=2)
        return response.status_code == 200
    except Exception:
        return False


def start() -> subprocess.Popen | None:
    """
    Start the Ollama server if it is not already running.
    Returns the Popen handle if we started it, or None if it was already running.
    """
    if is_running():
        logger.info("Ollama is already running.")
        return None

    logger.info("Starting Ollama server...")
    process = subprocess.Popen(
        ["ollama", "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Wait until the server is ready
    for _ in range(STARTUP_TIMEOUT * 2):  # poll every 0.5s
        if is_running():
            logger.info("Ollama server is ready.")
            return process
        time.sleep(0.5)

    process.terminate()
    raise RuntimeError("Ollama server did not start within the timeout period.")


def stop(process: subprocess.Popen | None) -> None:
    """
    Stop the Ollama server process if we started it.
    Does nothing if process is None (i.e. it was already running before us).
    """
    if process is not None:
        logger.info("Stopping Ollama server...")
        process.terminate()
        process.wait()
        logger.info("Ollama server stopped.")
