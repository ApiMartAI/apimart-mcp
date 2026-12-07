---
name: apimart-media
description: Generate images or short videos with the APIMart MCP tools (generate_image, generate_video, get_task). Use when the user asks for an image, illustration, mockup asset, b-roll or short video clip to be created and saved into the project.
---

# APIMart image and video generation

The `apimart` MCP server exposes three tools. Every call is a paid request billed to the user's APIMart balance, so confirm the size, duration and resolution before generating anything long or high-resolution.

## Images: `generate_image`

- Default model `z-image-turbo`: about $0.01 per image, roughly 10 seconds.
- `size` is an aspect ratio: `1:1`, `4:3`, `3:4`, `16:9`, `9:16`, `3:2`, `2:3`.
- `resolution` is optional: `1K` or `2K`.
- Set `output_dir` to a folder inside the project (for example `public/images`) when the image is meant to be used in code.

## Videos: `generate_video`

- Default model `seedance-2-5-flash`: 4-30 seconds, `480p` or `720p`, billed per second (a 5-second 480p clip cost $0.32 in our tests and took about two minutes).
- `audio` is on by default; turn it off for silent b-roll.
- `image_urls` takes public reference image URLs for image-to-video.
- If the job is not finished within `wait_seconds`, the tool returns a `task_id`. Do not generate again: call `get_task` with that id later to download the result.

## `get_task`

Checks a task and downloads the files once it is complete. Use it whenever a tool returns a `task_id` or reports an error that mentions one.

## Other models

Any APIMart image or video model id can be passed as `model`, but fields and limits differ per model. Check the model page on https://apimart.ai before using a non-default model, for example https://apimart.ai/model/z-image-turbo or https://apimart.ai/model/doubao-seedance-2-5-flash.

## Setup reminder

If the tools are missing or return an authentication error, the user needs an APIMart API key from https://apimart.ai/keys set as `APIMART_API_KEY`, and `uv` installed so that `uvx apimart-mcp` can run.
