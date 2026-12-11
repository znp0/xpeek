"""Command-line interface.

Commands:
    xpeek select          -- interactively pick and save a screen region
    xpeek translate       -- capture saved region -> OCR -> translate -> print
    xpeek ocr             -- select temporary region -> OCR -> copy or translate
    xpeek remote          -- pair a remote browser without opening a translation popup
    xpeek show-history    -- show latest 10 translations in a popup
    xpeek reset-size      -- restore default popup sizes, keeping placement
    xpeek history         -- print translation history in the terminal
    xpeek clear-history   -- wipe translation history
    xpeek update          -- fetch and install a release, keeping OCR engines
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from . import APPLICATION_ID, __version__
from .capture import CaptureError, capture_screen, select_region
from .clipboard import ClipboardError, copy_text
from .config import HISTORY_PATH, Config, ConfigError, Region
from .history import HistoryStore
from .notifications import notify_clipboard_copied
from .ocr import ENGINES, OcrError, extract_text
from .providers import PROVIDERS
from .region_state import REGION_PATH, load_region, save_region


def _source_language(value: str) -> str:
    return "auto" if value.lower() in ("auto", "detect") else value


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive integer") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def cmd_select(args: argparse.Namespace) -> int:
    Config.load()
    try:
        region = select_region()
    except CaptureError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    save_region(region)
    print(f"Saved region {region.as_geometry()} to {REGION_PATH}")
    return 0


def cmd_translate(args: argparse.Namespace) -> int:
    config = _ocr_config(args)
    region = load_region()
    if (args.provider or config.provider) == "clipboard":
        if region is None:
            print("No region has been saved yet. Run `xpeek select` first.", file=sys.stderr)
            return 1
        return _ocr_to_clipboard(config, region)

    return _translate_region(config, region, args)


def _translate_region(
    config: Config, region: Region | None, args: argparse.Namespace, *, temporary: bool = False
) -> int:
    config = replace(
        config,
        provider=args.provider if args.provider is not None else config.provider,
        source_lang=_source_language(
            args.source_lang if args.source_lang is not None else config.source_lang
        ),
        target_lang=args.target_lang if args.target_lang is not None else config.target_lang,
    )
    try:
        from .gui_process import run_gui_translation
        return run_gui_translation(
            config, mode="translate", region=region, persistent=args.persistent, temporary=temporary
        )
    except ImportError as exc:
        print(f"Error loading GUI: {exc}", file=sys.stderr)
        print("Install GTK4 and python-gobject, then rerun python3 setup.py install.", file=sys.stderr)
        return 1


def cmd_ocr(args: argparse.Namespace) -> int:
    config = _ocr_config(args)
    if args.provider != "clipboard":
        return _translate_region(config, None, args, temporary=True)
    try:
        region = select_region()
    except CaptureError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return _ocr_to_clipboard(config, region)


def _ocr_config(args: argparse.Namespace) -> Config:
    config = Config.load()
    config = replace(config, ocr_engine=args.ocr_engine or config.ocr_engine)
    if args.capture_backend is not None:
        options = {**config.ocr_options.get(config.ocr_engine, {}), "capture_backend": args.capture_backend}
        config = replace(config, ocr_options={**config.ocr_options, config.ocr_engine: options})
    return config


def _ocr_to_clipboard(config: Config, region: Region) -> int:
    try:
        capture = capture_screen(region, config.capture_backend, display=os.environ.get("GAMESCOPE_WAYLAND_DISPLAY"))
        image_path = capture.image
        if capture.warning:
            print(f"Warning: {capture.warning}", file=sys.stderr)
        try:
            text = extract_text(image_path, config.ocr_engine, config.ocr_options.get(config.ocr_engine, {}))
        finally:
            image_path.unlink(missing_ok=True)
        if not text.strip():
            print("No text detected; clipboard was left unchanged.", file=sys.stderr)
            return 1
        copy_text(text)
    except (CaptureError, OcrError, ClipboardError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("OCR text copied to clipboard.")
    notify_clipboard_copied()
    return 0


def cmd_remote(args: argparse.Namespace) -> int:
    config = Config.load()
    try:
        from .gui_process import run_gui_translation
        return run_gui_translation(config, mode="remote", remote_port=args.port)
    except ImportError as exc:
        print(f"Error loading GUI: {exc}", file=sys.stderr)
        return 1


def _remote_port(value: str) -> int:
    port = _positive_int(value)
    if port > 65535:
        raise argparse.ArgumentTypeError("port must be from 1 to 65535")
    return port


def cmd_show_history(args: argparse.Namespace) -> int:
    config = Config.load()
    try:
        from .gui_process import run_gui_translation
        return run_gui_translation(config, mode="last", display_limit=args.limit)
    except ImportError as exc:
        print(f"Error loading GUI: {exc}", file=sys.stderr)
        return 1


def cmd_history(args: argparse.Namespace) -> int:
    config = Config.load()
    if args.watch:
        from .history_watch import watch_history
        return watch_history(HISTORY_PATH, args.limit or 10)
    history = HistoryStore(limit=config.history_limit)
    entries = history.all()

    if not entries:
        print("No history yet.")
        return 0

    if args.limit:
        entries = entries[-args.limit :]

    for entry in entries:
        print(f"[{entry.timestamp}]")
        print(f"  OCR: {entry.ocr_text}")
        print(f"  Translation: {entry.translation}")
        print()
    return 0


def cmd_reset_size(args: argparse.Namespace) -> int:
    # Gio forwards to an open popup; otherwise reset state without opening GTK.
    try:
        from gi.repository import Gio
    except ImportError as exc:
        print(f"Error loading PyGObject: {exc}", file=sys.stderr)
        return 1
    from .window_state import reset_saved_size
    app = Gio.Application(application_id=APPLICATION_ID,
                          flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    app.connect("command-line", lambda *_args: 0 if reset_saved_size() else 1)
    status = app.run(["xpeek", json.dumps({"mode": "reset-size"})])
    if status == 0:
        print("Popup sizes restored to defaults.")
    return status


def cmd_clear_history(args: argparse.Namespace) -> int:
    config = Config.load()
    history = HistoryStore(limit=config.history_limit)
    history.clear()
    print("History cleared.")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    """Run the managed checkout's updater without loading user configuration."""
    try:
        environment = Path(sys.prefix)
        marker = environment / ".xpeek-install.json"
        if not marker.is_file():
            raise RuntimeError("Updating requires a setup.py-managed installation; run python3 setup.py install first.")
        state = json.loads(marker.read_text())
        project = Path(state["project"])
        if not project.is_absolute() or (project / ".venv").resolve() != environment.resolve():
            raise RuntimeError("Installation does not match its checkout; rerun python3 setup.py install.")
        installer = project / "setup.py"
        python = Path(sys.base_prefix) / "bin" / "python3"
        if not installer.is_file() or not python.is_file():
            raise RuntimeError("Checkout or distro Python is missing; restore the checkout and rerun setup.")
        command = [str(python), str(installer), "update"]
        if args.tag is not None:
            command.extend(["--tag", args.tag])
        if args.ocr_engines is not None:
            command.extend(["--ocr-engines", args.ocr_engines])
        return subprocess.run(command, cwd=project, check=False).returncode
    except KeyboardInterrupt:
        return 130
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    provider_choices = sorted([*PROVIDERS, "clipboard"])

    def add_translation_options(
        command_parser: argparse.ArgumentParser, provider_default: str | None, provider_help: str
    ) -> None:
        command_parser.add_argument(
            "-p", "--provider", choices=provider_choices, default=provider_default,
            help=provider_help + "; agy/claude/codex/opencode/pi require installed, authenticated CLIs",
        )
        command_parser.add_argument(
            "--ocr-engine", choices=ENGINES, default=None,
            help="Override the configured OCR engine without saving; install engines with setup.py",
        )
        command_parser.add_argument(
            "--capture-backend", choices=("desktop", "gamescope"), default=None,
            help=("Override the selected OCR engine's capture setting without saving (initially desktop); gamescope uses native "
                  "resolution on supported niri layouts, otherwise desktop with a terminal warning"),
        )
        command_parser.add_argument(
            "-s", "--source-lang", metavar="CODE", type=_source_language, default=None,
            help=(
                "Source language, e.g. en, or auto/detect for automatic detection; "
                "defaults to config (initially auto)"
            ),
        )
        command_parser.add_argument(
            "-t", "--target-lang", metavar="CODE", default=None,
            help="Target language for translation, e.g. ja; defaults to config (initially en)",
        )
        command_parser.add_argument(
            "--persistent", action=argparse.BooleanOptionalAction, default=None,
            help=("Append to a taller popup keeping the latest 10 translations; "
                  "--no-persistent restores desktop close-on-invocation behavior. "
                  "Defaults to the open popup's mode, or config when opening one"),
        )

    parser = argparse.ArgumentParser(
        prog="xpeek",
        description="Copy and translate screen text on Wayland.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "translate / ocr options (place after the command):\n"
            "  -p, --provider {" + ",".join(provider_choices) + "}\n"
            "                        Provider (translate: config; ocr: clipboard);\n"
            "                        clipboard copies OCR text without translation.\n"
            "  --ocr-engine {" + ",".join(ENGINES) + "}\n"
            "                        OCR engine (configured default, chosen during install).\n"
            "  --capture-backend {desktop,gamescope}\n"
            "                        Native gamescope capture or desktop (selected engine's setting).\n"
            "  -s, --source-lang CODE Source language; auto/detect requests detection.\n"
            "  -t, --target-lang CODE Target language for translation (configured default).\n\n"
            "  --persistent          Keep the popup open and append translations (latest 10).\n"
            "  --no-persistent       Use the default close-on-invocation behavior.\n\n"
            "Examples:\n"
            "  xpeek translate --provider ollama\n"
            "  xpeek translate -p gemini\n"
            "  xpeek translate -p codex\n"
            "  xpeek translate --persistent\n"
            "  xpeek translate --source-lang en --target-lang ja\n"
            "  xpeek translate -s auto -t vi\n"
            "  xpeek translate --provider=clipboard\n"
            "  xpeek translate --ocr-engine paddleocr-tiny\n"
            "  xpeek translate --capture-backend gamescope\n"
            "  xpeek ocr\n"
            "  xpeek ocr --ocr-engine paddleocr-small\n"
            "  xpeek ocr -p gemini -s auto -t en\n\n"
            "Use translate --help or ocr --help for window behavior and examples."
        ),
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"%(prog)s {__version__}",
        help=f"Show version ({__version__}) and exit",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_select = subparsers.add_parser(
        "select", help="Select and save the OCR region",
        description="Select a screen region and save it in the state directory without changing config.",
    )
    p_select.set_defaults(func=cmd_select)

    p_translate = subparsers.add_parser(
        "translate", help="Capture saved region, OCR, and translate or copy",
        description=(
            "Capture the saved region, run OCR, and translate with the selected provider.\n"
            "By default, an existing popup closes and the invocation exits.\n"
            "With --persistent, append results to a taller popup keeping the latest 10.\n"
            "Further calls reuse its mode; --no-persistent closes an existing desktop popup.\n"
            "Use the title-bar remote button to pair another browser.\n"
            "While remote output is active, every invocation translates instead of toggling.\n"
            "After closing, models stay loaded for ocr_keepalive_seconds (default: 60).\n"
            "Clipboard mode copies the OCR text and runs independently.\n\n"
            "Language codes depend on the provider. Language flags affect translation\n"
            "only; recognition languages depend on the installed OCR model."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  xpeek translate                 # configured default\n"
            "  xpeek translate --persistent    # append mode\n"
            "  xpeek translate --no-persistent # close an existing popup\n"
            "  xpeek translate --provider ollama\n"
            "  xpeek translate -p gemini\n"
            "  xpeek translate -s en -t ja\n"
            "  xpeek translate -s auto -t vi\n"
            "  xpeek translate --provider=clipboard\n"
            "  xpeek translate --ocr-engine paddleocr-tiny\n"
            "  xpeek translate --capture-backend gamescope\n\n"
            "Use xpeek ocr -p PROVIDER to translate a temporary region."
        ),
    )
    add_translation_options(
        p_translate, None,
        (
            "Override the configured provider without saving; "
            "clipboard copies OCR text without translation"
        ),
    )
    p_translate.set_defaults(func=cmd_translate)

    p_ocr = subparsers.add_parser(
        "ocr", help="Select a temporary region, OCR it, and copy or translate",
        description=(
            "Select a temporary region without changing the saved region.\n"
            "Default: copy its OCR text to the clipboard using wl-copy.\n"
            "With a translation provider, show the translation in an overlay.\n"
            "If a window already exists, a translation request closes it and exits\n"
            "without selecting a region, unless persistent or showing in a remote browser.\n"
            "--persistent appends to a taller popup keeping the latest 10 translations.\n"
            "Further calls reuse its mode; --no-persistent restores desktop close behavior.\n"
            "Use the title-bar remote button to pair another browser.\n"
            "While remote output is active, every translation invocation translates.\n"
            "After closing, models stay loaded for ocr_keepalive_seconds (default: 60).\n"
            "Clipboard mode runs independently and ignores persistence flags.\n\n"
            "Language flags affect translation only, not OCR recognition."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  xpeek ocr                       # temporary region -> clipboard\n"
            "  xpeek ocr -p google             # temporary region -> translation\n"
            "  xpeek ocr -p google --persistent # append a temporary-region translation\n"
            "  xpeek ocr -p gemini -s auto -t en\n"
            "  xpeek ocr --ocr-engine paddleocr-small\n"
            "  xpeek ocr --capture-backend gamescope\n\n"
            "Use translate -p=clipboard to copy text from the saved region."
        ),
    )
    add_translation_options(
        p_ocr, "clipboard",
        "Translation provider; defaults to clipboard (copy original OCR text)",
    )
    p_ocr.set_defaults(func=cmd_ocr)

    p_remote = subparsers.add_parser(
        "remote", help="Open remote browser pairing without a translation popup",
        description="Open the address in a browser on another device on the same local network, or scan the QR, then approve the matching code on the desktop. No capture or translation runs. The default TCP port is 38853. The command exits when the background viewer is ready or startup fails; closing the terminal does not stop it. Keep the pairing window open until the browser connects.",
    )
    p_remote.add_argument("--port", type=_remote_port, default=None, help="TCP listening port (default: 38853); close the current session before changing it")
    p_remote.set_defaults(func=cmd_remote)

    p_show_history = subparsers.add_parser(
        "show-history", help="Show recent translations in a popup (default: latest 10)",
        description=("Show recent saved translations, oldest first, scrolled to the bottom. "
                     "If a popup already exists, close it and exit."),
    )
    p_show_history.add_argument(
        "-n", "--limit", type=_positive_int, default=10, metavar="N",
        help="Show the latest N saved translations; positive integer (default: 10)",
    )
    p_show_history.set_defaults(func=cmd_show_history)

    p_reset = subparsers.add_parser(
        "reset-size", help="Restore default popup sizes, keeping position",
        description=("Restore the 500-pixel width and the normal/persistent heights "
                     "of 400/700 logical pixels. Resize an open popup immediately, "
                     "keeping its position, content, and mode; otherwise save for the next opening."),
    )
    p_reset.set_defaults(func=cmd_reset_size)

    p_history = subparsers.add_parser(
        "history", help="Print or watch translation history in the terminal",
        description=(
            "Print saved OCR text and translations, oldest first. With --watch, "
            "open a scrollable live view of the latest 10 entries by default. "
            "New entries follow the bottom unless you scroll up. "
            "Scroll with arrows, Page Up/Down, Home/End, or the mouse wheel; Ctrl+C exits."
        ),
    )
    p_history.add_argument(
        "-n", "--limit", type=_positive_int, default=None, metavar="N",
        help="Show the latest N entries; positive integer (default: all, or 10 with --watch)",
    )
    p_history.add_argument(
        "-w", "--watch", action="store_true",
        help="Watch for changes in a scrollable terminal view; Ctrl+C exits",
    )
    p_history.set_defaults(func=cmd_history)

    p_clear = subparsers.add_parser("clear-history", help="Clear translation history")
    p_clear.set_defaults(func=cmd_clear_history)

    p_update = subparsers.add_parser(
        "update", help="Fetch and install the latest release, keeping installed OCR engines",
        description=("Run the managed checkout's setup.py updater from any directory. "
                     "Fetch the latest stable release and reinstall without an engine prompt. "
                     "Stops the popup and OCR models automatically; a clean checkout is required. "
                     "Config settings and state are preserved; only $schema is refreshed."),
    )
    p_update.add_argument("--tag", metavar="vX.Y.Z", help="Choose a specific release, including an older version")
    p_update.add_argument(
        "--ocr-engines", metavar="ENGINE[,ENGINE...]",
        help="Override installed engine selection: all or comma-separated engine names",
    )
    p_update.set_defaults(func=cmd_update)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        from .ocr import shutdown_backends
        shutdown_backends()


if __name__ == "__main__":
    sys.exit(main())
