# Live TV

A simple TV-friendly channel page (Malayalam, Tamil, Hindi, English) for a Samsung TV browser.
Channel links come from the free, public [iptv-org](https://github.com/iptv-org/iptv) playlists.

- `index.html` – the page (open it in the TV browser, use the remote's arrows and OK)
- `channels.json` – tested working channels
- `update_channels.py` – rebuilds `channels.json`; runs daily via GitHub Actions
- `blocked.txt` – streams that failed real playback tests and are skipped
