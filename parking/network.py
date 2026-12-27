"""The phone link: which addresses to use, whether it works now, and how to set it (D-018)."""

from __future__ import annotations

import ipaddress
import re
import shutil
import socket
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .config import Config, ConfigError, load_config

LAPTOP = "127.0.0.1"
COMMAND = "python -m parking phone"


@dataclass(frozen=True)
class PhoneStatus:
    ok: bool
    link: str | None
    problem: str | None
    fix: str | None


def on_laptop(host: str | None) -> bool:
    """True for names that always mean 'this same computer'."""
    if not host:
        return False
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def phone_base(url: str) -> str | None:
    """The address phones can use, or None if it only works on this laptop."""
    host = urlsplit(url).hostname if url else None
    if not host or on_laptop(host):
        return None
    try:
        return None if ipaddress.ip_address(host).is_unspecified else url
    except ValueError:
        return url


def wifi_addresses() -> list[str]:
    """This laptop's private IPv4 addresses. The one used for the network comes first."""
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # chooses a network card; sends nothing
            found.append(probe.getsockname()[0])
        except OSError:
            pass
    try:
        found += [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    good = []
    for address in found:
        ip = ipaddress.ip_address(address)
        if ip.is_private and not (ip.is_loopback or ip.is_link_local) and address not in good:
            good.append(address)
    return good


def answers(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def _number(host: str) -> bool:
    try:
        return bool(ipaddress.IPv4Address(host))
    except ValueError:
        return False


def listen_on(config: Config) -> str:
    """Where the service answers: always this laptop, and the Wi-Fi if a phone link is set."""
    if config.host == "0.0.0.0":  # noqa: S104 - an old setting that some teams use
        return f"0.0.0.0:{config.port}"
    here = wifi_addresses()
    places = [LAPTOP]
    link = phone_base(config.public_base_url)
    for host in (config.host, urlsplit(link).hostname if link else None):
        # An address that this laptop no longer has would stop the whole service.
        if host and host in here and host not in places:
            places.append(host)
    return " ".join(f"{host}:{config.port}" for host in places)


def phone_status(config: Config) -> PhoneStatus:
    """Checked again on every call, because a hotspot can change the address."""
    link = phone_base(config.public_base_url)
    if link is None:
        return PhoneStatus(
            False,
            None,
            "Phone link is not set up.",
            f"In a PowerShell window in the project folder, run: {COMMAND}. Then restart.",
        )
    parts, here = urlsplit(link), wifi_addresses()
    host, port = parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)
    if _number(host) and host not in here:
        if not here:
            return PhoneStatus(
                False,
                link,
                "This laptop is not connected to Wi-Fi.",
                "Connect the laptop and the phones to the same Wi-Fi or hotspot.",
            )
        return PhoneStatus(
            False,
            link,
            f"The Wi-Fi address changed. The link still says {host}.",
            f"This laptop is now {here[0]}. Run: {COMMAND}. Then restart.",
        )
    if _number(host) and not answers(host, port):
        return PhoneStatus(
            False,
            link,
            "The website does not answer on the Wi-Fi address.",
            "Stop the website with Ctrl+C and start it again.",
        )
    return PhoneStatus(True, link, None, None)


def _change(text: str, name: str, value: str) -> str:
    old = rf"(?m)^({name}\s*=\s*)(\"[^\"\n]*\"|\[[^\]]*\])"
    changed, count = re.subn(old, rf"\g<1>{value}", text)
    if count != 1:
        raise ConfigError(f"Add one line '{name} = ' under [server] in the settings file first.")
    return changed


def set_link(path: Path, address: str) -> str:
    """Write the link into the settings file. Every other line stays as it is."""
    config, text = load_config(path), path.read_text(encoding="utf-8")
    link = f"http://{address}:{config.port}"
    old = {urlsplit(config.public_base_url).hostname, config.host}
    hosts = [h for h in config.allowed_hosts if on_laptop(h) or not (_number(h) and h in old)]
    hosts += [h for h in (LAPTOP, address) if h not in hosts]
    text = _change(text, "public_base_url", f'"{link}"')
    text = _change(text, "allowed_hosts", "[" + ", ".join(f'"{h}"' for h in hosts) + "]")
    if not on_laptop(config.host):
        text = _change(text, "host", f'"{LAPTOP}"')
    trial = path.with_name(path.name + ".new")
    try:
        trial.write_text(text, encoding="utf-8", newline="\n")
        load_config(trial)  # never leave a settings file that cannot be read
        shutil.copy2(path, path.with_name(path.name + ".before-phone"))
        trial.replace(path)
    finally:
        trial.unlink(missing_ok=True)
    return link


def set_up(path: Path, wanted: str | None = None, sure: bool = False) -> int:
    """The `phone` command: shows the address, asks, and saves."""
    config, here = load_config(path), wifi_addresses()
    if wanted and wanted not in here:
        raise ConfigError(f"This laptop does not have the address {wanted}.")
    if not here:
        raise ConfigError("No Wi-Fi address found. Connect to the Wi-Fi or hotspot first.")
    address = wanted or here[0]
    link = f"http://{address}:{config.port}"
    print(f"Phones will open: {link}")
    if len(here) > 1 and not wanted:
        print(f"Other addresses of this laptop: {', '.join(here[1:])}. Choose with --address.")
    known = config.public_base_url == link and address in config.allowed_hosts
    if known and on_laptop(config.host):
        print("This is already set. If a phone cannot open it, read the steps below.")
    else:
        ask = "Save this in the settings? (y/n) "
        if not sure and input(ask).strip().lower() not in ("y", "yes"):
            print("Nothing was changed.")
            return 0
        set_link(path, address)
        print(f"Saved. The old settings are in {path.name}.before-phone. Restart the website now.")
    print(
        "\nIf a phone cannot open the link:\n"
        "1. Put the phone and the laptop on the same Wi-Fi or hotspot.\n"
        "2. Windows Settings, Network & internet, Wi-Fi, your network: choose Private network.\n"
        "3. When Windows asks, allow Python on private networks.\n"
        "4. College Wi-Fi often blocks this. Use a phone hotspot instead."
    )
    return 0
