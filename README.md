# xpeek

Copy and translate screen text on Linux/Wayland, or read translations on your phone. Mainly developed for gaming dialogue and subtitles; other uses have not been thoroughly tested.

![xpeek translating game dialogue into Vietnamese in a persistent popup](docs/images/xpeek-in-action.png)

## Install

Requires Python 3.10+, GTK4/PyGObject, `grim`, `slurp`, and `wl-copy`. Install `gtk4-layer-shell` for popup placement on niri and other layer-shell desktops.

```bash
# Arch / CachyOS
sudo pacman -S python python-pip python-gobject gtk4 gtk4-layer-shell grim slurp wl-clipboard
git clone https://github.com/znp0/xpeek.git
cd xpeek
python3 setup.py install
```

To select OCR engines without a prompt:

```bash
python3 setup.py install --ocr-engines rapidocr,paddleocr-tiny
```

If `xpeek` is not found, add `~/.local/bin` to your PATH:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

## Use

```bash
xpeek select                     # Save a screen region
xpeek translate -t vi            # Translate it into Vietnamese
xpeek translate --persistent -t vi # Keep the latest 10 translations together
xpeek translate -p clipboard     # Copy text from the saved region
xpeek ocr                        # Select a temporary region and copy its text
```

See [usage](docs/usage.md) for commands and options.

## Remote display

```bash
xpeek remote
```

Display translations in another browser on the same local network. Open the displayed address or scan the QR code, then approve the matching code on the desktop. `xpeek translate` sends translations to that browser. See [remote options](docs/usage.md#remote-browser-display).

## Configure

Edit `~/.config/xpeek/config.json`. The default is Google Translate with automatic language detection and English output.

| Provider | Setup |
| --- | --- |
| `google` | No key needed |
| `deepl`, `openai`, `gemini` | Set the corresponding API key in `.env` or your environment |
| `ollama` | Run a local Ollama server with your chosen model |
| `agy`, `claude`, `codex`, `opencode`, `pi` | Install and sign in to the CLI version of the tool |

```bash
cp -n .env.example .env           # Fill in the API keys you need
xpeek translate -p codex -t vi    # Or use an authenticated agent CLI
```

See the [example config](config.example.json) and [configuration reference](docs/configuration.md) for provider, OCR, and capture settings.

## Update

```bash
xpeek update
```

Requires a managed installation and a clean git checkout. Keeps your settings, history, and installed OCR engines. To choose a release, use `xpeek update --tag vX.Y.Z`.

## Uninstall

Run from the checkout:

```bash
python3 setup.py uninstall
```

Add `--remove-config` to also remove settings, the saved region, and window placement. History is kept in either case.

## Contact

If you have any questions, ask me on [Discord](https://discord.gg/SZntdmMsUW).

## License

[MIT](LICENSE). Copyright (C) 2026 NguyenXuanVinh and xpeek contributors.
