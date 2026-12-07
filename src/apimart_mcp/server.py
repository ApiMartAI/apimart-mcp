"""APIMart MCP server: image and video generation tools over stdio."""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from . import __version__, client

mcp = MCPServer(
    name="apimart",
    title="APIMart",
    description="Generate images and videos with APIMart models (Z-Image-Turbo, Seedance 2.5 Flash and more) from any MCP client.",
    version=__version__,
    website_url="https://apimart.ai",
    instructions=(
        "Generate images and videos with models hosted on APIMart. Every call is billed to the "
        "user's APIMart balance: tell the user the model, duration and resolution before long or "
        "high-resolution video jobs. Generated files are saved locally; report the file paths and cost."
    ),
)


def _key() -> str:
    key = os.environ.get("APIMART_API_KEY", "").strip()
    if not key:
        raise client.APIMartError("APIMART_API_KEY is not set. Create a key at https://apimart.ai/keys")
    return key


def _out_dir(output_dir: str | None) -> Path:
    if output_dir:
        return Path(output_dir)
    return Path(os.environ.get("APIMART_OUTPUT_DIR") or Path.home() / "apimart-output")


def _finish(key: str, task_id: str, model: str, output_dir: str | None, wait_seconds: float,
            interval: float, started: float) -> dict:
    task = client.wait(key, task_id, wait_seconds, interval)
    status = task.get("status")
    summary = {"task_id": task_id, "status": status}
    if model:
        summary["model"] = model
    if status == "completed":
        out = _out_dir(output_dir)
        files = [client.download(u, out, task_id, i) for i, u in enumerate(client.result_urls(task), 1)]
        summary.update(files=[str(p) for p in files], cost_usd=task.get("cost"))
    elif status in ("failed", "cancelled"):
        summary["error"] = (task.get("error") or {}).get("message", "no error message")
        summary["note"] = "Failed tasks are not charged."
    else:
        summary["progress"] = task.get("progress")
        summary["note"] = "Still running. Call get_task with this task_id later to download the result."
    summary["seconds"] = round(time.monotonic() - started, 1)
    return summary


@mcp.tool()
async def generate_image(
    prompt: str,
    model: str = "z-image-turbo",
    size: str = "1:1",
    resolution: str | None = None,
    output_dir: str | None = None,
) -> dict:
    """Generate an image from a text prompt and save it locally.

    Args:
        prompt: What to draw (English or Chinese).
        model: APIMart image model id. Default z-image-turbo (fast, about $0.01 per image).
        size: Aspect ratio such as 1:1, 4:3, 3:4, 16:9, 9:16, 3:2, 2:3.
        resolution: Optional tier, 1K or 2K for z-image-turbo.
        output_dir: Folder for the file. Default $APIMART_OUTPUT_DIR or ~/apimart-output.
    """
    key = _key()
    payload: dict = {"model": model, "prompt": prompt, "size": size}
    if resolution:
        payload["resolution"] = resolution
    started = time.monotonic()
    task_id = await asyncio.to_thread(client.submit, key, "images", payload)
    return await asyncio.to_thread(_finish, key, task_id, model, output_dir, 300, 3, started)


@mcp.tool()
async def generate_video(
    prompt: str,
    model: str = "seedance-2-5-flash",
    duration: int = 5,
    resolution: str = "480p",
    size: str = "16:9",
    audio: bool = True,
    image_urls: list[str] | None = None,
    output_dir: str | None = None,
    wait_seconds: int = 240,
) -> dict:
    """Generate a short video (with sound by default) and save it locally.

    Video jobs usually take about two minutes. If the job is not done within
    wait_seconds, the task_id is returned; call get_task later to download it.

    Args:
        prompt: What should happen in the video.
        model: APIMart video model id. Default seedance-2-5-flash (4-30 s, 480p or 720p, billed per second).
        duration: Length in seconds.
        resolution: 480p or 720p for the default model.
        size: Aspect ratio: 16:9, 4:3, 1:1, 3:4, 9:16, 21:9 or adaptive.
        audio: Generate sound.
        image_urls: Optional public reference image URLs.
        output_dir: Folder for the file. Default $APIMART_OUTPUT_DIR or ~/apimart-output.
        wait_seconds: How long to wait before returning the task_id instead (max 900).
    """
    key = _key()
    payload: dict = {
        "model": model,
        "prompt": prompt,
        "duration": duration,
        "resolution": resolution,
        "size": size,
        "generate_audio": audio,
    }
    if image_urls:
        payload["image_urls"] = image_urls
    started = time.monotonic()
    task_id = await asyncio.to_thread(client.submit, key, "videos", payload)
    wait_for = max(0, min(int(wait_seconds), 900))
    return await asyncio.to_thread(_finish, key, task_id, model, output_dir, wait_for, 10, started)


@mcp.tool()
async def get_task(task_id: str, download: bool = True, output_dir: str | None = None) -> dict:
    """Check an APIMart image or video task and, when it has completed, download the result.

    Args:
        task_id: The id returned by generate_image or generate_video.
        download: Save the result files when the task is complete.
        output_dir: Folder for the files. Default $APIMART_OUTPUT_DIR or ~/apimart-output.
    """
    key = _key()
    client.check_task_id(task_id)
    if download:
        return await asyncio.to_thread(_finish, key, task_id, "", output_dir, 0, 0, time.monotonic())
    task = await asyncio.to_thread(client.get_task, key, task_id)
    return {"task_id": task_id, "status": task.get("status"), "progress": task.get("progress"),
            "cost_usd": task.get("cost")}


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
