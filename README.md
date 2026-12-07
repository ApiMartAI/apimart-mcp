# APIMart MCP Server

An [MCP](https://modelcontextprotocol.io) server that lets Claude Desktop, Claude Code, Cursor, VS Code and other MCP clients generate images and videos with models hosted on [APIMart](https://apimart.ai), an OpenAI-compatible API platform for text, image, video and audio models.

<!-- mcp-name: io.github.ApiMartAI/apimart-mcp -->

The server handles APIMart's asynchronous task flow for you: it submits the job, polls until it finishes, and downloads the result before the temporary URL expires.

## Tools

| Tool | What it does |
|---|---|
| `generate_image` | Text to image. Default model `z-image-turbo` (1K or 2K, about $0.01 per image). |
| `generate_video` | Text or reference images to video, with sound. Default model `seedance-2-5-flash` (4-30 s, 480p or 720p, billed per second). |
| `get_task` | Check a task by id and download the result when it is ready. Useful for long video jobs. |

Files are saved to `~/apimart-output` unless you pass `output_dir` or set `APIMART_OUTPUT_DIR`. Each tool returns the file paths and the charged cost.

## Requirements

- An APIMart API key. Create one on the [APIMart keys page](https://apimart.ai/keys). Generations are billed to your APIMart balance; failed tasks are not charged.
- Python 3.10+ and [uv](https://docs.astral.sh/uv/) (for `uvx`), or `pip`.

## Setup

### Claude Desktop / Cursor / any client with a JSON config

```json
{
  "mcpServers": {
    "apimart": {
      "command": "uvx",
      "args": ["apimart-mcp"],
      "env": {
        "APIMART_API_KEY": "your-apimart-key"
      }
    }
  }
}
```

- Claude Desktop: `claude_desktop_config.json` (Settings, Developer, Edit Config).
- Cursor: `~/.cursor/mcp.json`.

### Cursor plugin

This repository is also a Cursor plugin (`.cursor-plugin/plugin.json`): it installs the MCP server plus an `apimart-media` skill. Set `APIMART_API_KEY` in your environment before starting Cursor.

### Claude Code

```bash
claude mcp add apimart --env APIMART_API_KEY=your-apimart-key -- uvx apimart-mcp
```

### Docker

```bash
docker build -t apimart-mcp .
docker run -i --rm -e APIMART_API_KEY -v "$HOME/apimart-output:/data" apimart-mcp
```

Inside the container files are written to `/data`; mount a host folder there to keep them.

### With pip

```bash
pip install apimart-mcp
```

Then use `"command": "apimart-mcp"` with no args in the JSON config.

## Examples

Ask your assistant:

- "Generate a 16:9 2K image of a lighthouse at dusk, flat vector style."
- "Make a 5-second 480p video of a paper boat drifting on a calm lake at sunrise, with ambient water sounds."
- "Check APIMart task task_01... and download the video."

Typical timings from our tests: an image takes about 11 seconds; a 5-second 480p video takes about 2 minutes and cost $0.32.

## Models

The defaults are chosen for speed and price. Any other APIMart image or video model id can be passed as `model`, but models differ in their fields and limits, so check the model's page first:

- [Z-Image-Turbo](https://apimart.ai/model/z-image-turbo): fast text-to-image, English and Chinese prompts.
- [Seedance 2.5 Flash](https://apimart.ai/model/doubao-seedance-2-5-flash): 4-30 s video at 480p or 720p from text, images, video or audio references, with generated sound.

## Configuration

| Variable | Required | Meaning |
|---|---|---|
| `APIMART_API_KEY` | yes | Your APIMart API key |
| `APIMART_OUTPUT_DIR` | no | Where files are saved (default `~/apimart-output`) |

## Security

- The API key is only sent to `https://api.apimart.ai`; the host is fixed in the code and redirects on authenticated calls are refused.
- Task ids returned by the API are validated before being used in file names, and files are only written inside the output folder.
- Prompts and reference images are sent to APIMart's API. Don't include confidential data.

## License

MIT
