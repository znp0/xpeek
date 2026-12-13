# Configuration

Edit `$XDG_CONFIG_HOME/xpeek/config.json` (default `~/.config/xpeek/config.json`). See [config.example.json](../config.example.json) and [config.schema.json](../config.schema.json). If the file is missing, run `python3 setup.py install`.

Command flags override settings for one invocation. Reinstalling preserves existing settings.

| Setting | Default | Values or behavior |
| --- | --- | --- |
| `provider` | `google` | Provider name below, or `clipboard` |
| `source_lang` | `auto` | Language code; `auto` or `detect` requests detection |
| `target_lang` | `en` | Target language code |
| `persistent_window` | `false` | Append the latest 10 translations |
| `history_limit` | `100` | Positive maximum number of saved translations |
| `remote_bottom_spacing_percent` | `30` | Space below remote translations, 0–100% of screen height |
| `ocr_keepalive_seconds` | `60` | Idle seconds to retain OCR models after closing; 0 disables retention |
| `ocr_engine` | Selected during setup | An installed engine listed below |
| `ocr_options` | `{}` | Settings keyed by OCR engine |
| `provider_options` | `{}` | Settings keyed by provider |

## Providers

| Provider | Authentication | Options under `provider_options.NAME` |
| --- | --- | --- |
| `google` | None | None |
| `deepl` | `DEEPL_API_KEY` | `api_key` |
| `openai` | `OPENAI_API_KEY` | `api_key`, `model`, `base_url` |
| `gemini` | `GEMINI_API_KEY` | `api_key`, `model` |
| `ollama` | Local server | `model`, `host`, `num_gpu` |
| `agy`, `claude`, `codex`, `opencode`, `pi` | Authenticated CLI | `executable`, `model`, `timeout` |

The Gemini provider defaults to `gemini-3.1-flash-lite`. Set `provider_options.gemini.model` to override it.

API keys can be exported or saved in the checkout's `.env`:

```bash
cp -n .env.example .env
```

Exported variables take precedence over `.env`. A nonempty `api_key` in config overrides both; empty or null uses the environment. For OpenAI, `base_url: null` uses the default endpoint. For Ollama, `num_gpu: 0` requests CPU processing; null uses the server default.

## Agent CLI providers

Install and authenticate the CLI version of Antigravity (`agy`), Claude Code (`claude`), Codex (`codex`), OpenCode (`opencode`), or Pi (`pi`). The CLI must support non-interactive prompts and be on PATH, or have an explicit executable path. Desktop applications are not supported; no xpeek API key is required.

| Option | Default | Values or behavior |
| --- | --- | --- |
| `executable` | `null` | Command name or executable path, including `~/`; null uses the provider name |
| `model` | `null` | Model accepted by the CLI's `--model` option; omitted or null uses its default |
| `timeout` | `120` | Finite positive timeout in seconds |

```json
{
  "provider": "claude",
  "provider_options": {
    "claude": {"model": "haiku", "timeout": 90}
  }
}
```

OpenCode uses `provider/model` names; Pi also accepts provider-qualified models.

## OCR settings

Supported engines: `rapidocr`, `paddleocr-tiny`, and `paddleocr-small`. Paddle requires glibc Linux on x86_64.

```bash
python3 setup.py install --ocr-engines all
xpeek translate --ocr-engine paddleocr-small
python3 setup.py remove-engines paddleocr-small
```

Removing an engine preserves config; change `ocr_engine` if it points to the removed engine. At least one engine must remain installed.

| Option in `ocr_options.ENGINE` | Default | Values |
| --- | --- | --- |
| `capture_backend` | `desktop` | `desktop` or `gamescope` |
| `threads` | `1` | Integer 1–4 |
| `scale` | `1` | Finite positive factor; 0.5 halves each dimension |
| `preprocess` | `none` | `none` or `grayscale` |

```json
{
  "ocr_engine": "paddleocr-small",
  "ocr_options": {
    "paddleocr-small": {"threads": 1, "scale": 0.5, "preprocess": "none"}
  }
}
```

OCR language support depends on the engine, independently of translation language flags.

## Capture

`desktop` captures the displayed region. `gamescope` captures the native game frame on supported niri layouts and otherwise falls back to desktop capture.

Native capture requires `gamescopectl` and a fullscreen or borderless gamescope window with explicit native dimensions, matching aspect ratios, standard auto/fit scaling, and one unrotated output. Other compositors and unsupported layouts use desktop capture.

```bash
xpeek translate --capture-backend gamescope
xpeek ocr --capture-backend desktop
```

Set `capture_backend` under each engine's `ocr_options`, not at the top level. Selecting another engine also selects its capture options; the command flag overrides them for one invocation.
