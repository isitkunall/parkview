# Phones, QR code and links

Task 048 • 2026-12-27

## Set up for the demo

1. Turn on a private phone hotspot. Connect the laptop and the test phone to it.
2. Find the laptop's Wi-Fi address with `ipconfig`, for example 192.168.1.20.
3. In `config.toml`, change `[server]`:

```toml
host = "192.168.1.20"
allowed_hosts = ["127.0.0.1", "localhost", "192.168.1.20"]
public_base_url = "http://192.168.1.20:8000"
```

4. Restart with `scripts\start.ps1`. If Windows asks, allow Python on **private** networks only.
5. Open `/f/demo-lot/sign` on the laptop. Scan the QR, or type the address under it.

The address can change when the hotspot restarts. Check it before each demo.

## Limits

- The link works **only on the same Wi-Fi or hotspot**. A visitor at home cannot open it.
- Sharing a link before arrival needs a public web address. This project does not allow that.
- The QR is not shown if the address works only on the laptop, such as `localhost`.
- The QR comes only from `config.toml`. A false address in a request cannot change it.
- The connection is not encrypted (http). Do not enter private details.

**Not yet tested with a real phone.** That is part of the rehearsal.
