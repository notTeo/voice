"""Phone mode: lets a phone on the same Wi-Fi use the voice, with a password. Start it with start-phone.command

The page goes over https, because phones only give the microphone to such pages. The certificate is made on this Mac,
so the phone does not know it and shows a warning the first time.
"""
import base64
import binascii
import secrets
import subprocess
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "phone"  # Private: the password and the key. Git ignores it.
PORT = 8443
EASY = "abcdefghjkmnpqrstuvwxyz23456789"  # Without letters that look alike.
THIS_MAC = ("127.0.0.1", "::1")


def name():
    """The Mac's name on the Wi-Fi. Unlike its number, it does not change."""
    return subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True, check=True).stdout.strip() + ".local"


def password():
    """Made once and kept. Delete the file to get a new one."""
    path = FOLDER / "password.txt"
    if not path.exists():
        FOLDER.mkdir(mode=0o700, exist_ok=True)
        path.touch(mode=0o600)
        path.write_text("".join(secrets.choice(EASY) for _ in range(12)) + "\n", encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


def allowed(address, header):
    """This Mac always gets in. Everyone else needs the password, with any username."""
    if address in THIS_MAC:
        return True
    kind, _, value = (header or "").partition(" ")
    try:
        given = base64.b64decode(value, validate=True).partition(b":")[2]
    except (binascii.Error, ValueError):
        return False
    expected = password().encode()
    return kind.lower() == "basic" and bool(expected) and secrets.compare_digest(given, expected)


def certificate(host):
    """Paths of the certificate and its key. Made again only when it is about to end or the Mac has a new name."""
    cert, key = FOLDER / f"{host}.crt", FOLDER / f"{host}.key"
    still_good = cert.exists() and key.exists() and not subprocess.run(
        ["/usr/bin/openssl", "x509", "-checkend", "604800", "-noout", "-in", str(cert)], capture_output=True).returncode
    if not still_good:
        FOLDER.mkdir(mode=0o700, exist_ok=True)
        key.touch(mode=0o600)
        settings = FOLDER / "openssl.cnf"
        settings.write_text(f"[req]\nprompt=no\ndistinguished_name=name\nx509_extensions=more\n[name]\nCN={host}\n"
                            f"[more]\nsubjectAltName=DNS:{host}\nextendedKeyUsage=serverAuth\n", encoding="utf-8")
        subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-sha256", "-nodes", "-days", "365",
                        "-config", str(settings), "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
        settings.unlink()
        key.chmod(0o600)
    return cert, key
