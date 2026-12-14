# Usage

Run `xpeek --help` or `xpeek COMMAND --help` for all options. Use `xpeek --version` to check your installed version.

## Translate or copy text

```bash
xpeek select                         # Save a region; Escape cancels
xpeek translate -t vi                # Translate the saved region into Vietnamese
xpeek translate -p gemini -s auto -t vi
xpeek translate -p clipboard         # Copy text from the saved region
xpeek ocr                            # Select a temporary region and copy its text
xpeek ocr -p google -t vi            # Translate a temporary region
```

`ocr` leaves your saved region unchanged. Clipboard commands copy the original text; if no text is found, your clipboard stays unchanged.

Both `translate` and `ocr` accept these options for one command without changing your configuration:

| Option | Purpose |
| --- | --- |
| `-p`, `--provider NAME` | Choose a provider; defaults to config for `translate`, clipboard for `ocr` |
| `-s`, `--source-lang CODE` | Source language; `auto` or `detect` requests detection |
| `-t`, `--target-lang CODE` | Target language, such as `en`, `vi`, or `ja` |
| `--ocr-engine NAME` | Choose an installed OCR engine |
| `--capture-backend desktop` | Capture the displayed screen region |
| `--capture-backend gamescope` | Try native game capture on supported niri setups |
| `--persistent` | Keep the latest 10 translations together |
| `--no-persistent` | Return to normal popup mode |

See [configuration](configuration.md) for providers, OCR engines, and capture requirements. Translation language flags do not change OCR language support.

## Popup and history

Normal translation commands toggle the popup. `--persistent` appends the latest 10 translations. Later calls keep the open popup's mode unless overridden.

```bash
xpeek translate --persistent -t vi
xpeek show-history                  # Open the latest 10 saved translations
xpeek show-history -n 20             # Show more saved translations
xpeek history -n 5                   # Print recent history in the terminal
xpeek history --watch                # Follow new translations in the terminal
xpeek clear-history                 # Delete saved translation history
xpeek reset-size                    # Restore default popup dimensions
```

`show-history` closes an already-open popup; run it again to open history.

## Remote browser display

`xpeek remote` opens pairing for displaying translations in another browser on the same local network.

```bash
xpeek remote                 # Pair a browser; default TCP port 38853
xpeek remote --port 40000    # Use another port
```

Open the displayed address or scan the QR code on the other device, compare the pairing codes, and click **Approve** on the desktop. `xpeek translate` sends translations to the paired browser; `--persistent` keeps the latest 10. Reloading the page requires approval again.

End the current session before changing ports. If connection fails, use the displayed `http://` address, try **Other network addresses**, and check that the desktop firewall allows the selected TCP port. If the connecting device uses Private DNS or DNS filtering, try temporarily disabling it and reconnecting; these settings can interfere with local connections on some devices or networks.

## Update and uninstall

```bash
xpeek update                                     # Install the latest stable release
xpeek update --tag vX.Y.Z                        # Choose a published release
python3 setup.py remove-engines paddleocr-small  # Remove an OCR engine
python3 setup.py uninstall                       # Remove xpeek
```

Updates require a managed installation and a clean git checkout. They preserve settings, history, and installed engines. Run the setup commands from the checkout; keep at least one OCR engine installed, and change `ocr_engine` in config if you remove its selected engine.

Uninstall keeps settings and history. Add `--remove-config` to also remove settings, the saved region, and window placement; history is still kept.
