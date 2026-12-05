"""WK Remote: bake the company server, key and app name into the client at build time.

Runs on the GitHub Actions Windows runner, after checkout and before the build.
Reads two repository secrets through the environment:
  WK_SERVER  the ID server's host name, e.g. remote.example.com
  WK_KEY     the content of id_ed25519.pub from the server's data folder
Stops the build with an error if a secret is missing or a pattern is not found,
so a client that would silently talk to the public RustDesk servers is never produced.
"""
import os
import pathlib
import re
import sys

APP_NAME = os.environ.get("WK_APP_NAME", "WKRemote")
CONFIG = pathlib.Path("libs/hbb_common/src/config.rs")


def fail(msg):
    print(f"::error::WK Remote patch: {msg}")
    sys.exit(1)


server = os.environ.get("WK_SERVER", "").strip()
key = os.environ.get("WK_KEY", "").strip()
if not server:
    fail("secret WK_SERVER is empty. Add it in Settings > Secrets and variables > Actions.")
if not key:
    fail("secret WK_KEY is empty. Paste the content of id_ed25519.pub from the server.")
if not re.fullmatch(r"[A-Za-z0-9.\-:\[\]]+", server):
    fail("WK_SERVER must be a host name or IP, without http:// or a path.")
if not re.fullmatch(r"[A-Za-z0-9+/=]+", key):
    fail("WK_KEY does not look like a base64 public key.")
if not CONFIG.exists():
    fail(f"{CONFIG} not found. Check out the repository with submodules.")

src = CONFIG.read_text(encoding="utf-8")
rules = [
    (r'pub const RENDEZVOUS_SERVERS: &\[&str\] = &\[[^\]]*\];',
     f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{server}"];'),
    (r'pub const RS_PUB_KEY: &str = "[^"]*";',
     f'pub const RS_PUB_KEY: &str = "{key}";'),
    (r'pub static ref APP_NAME: RwLock<String> = RwLock::new\("[^"]*"\.to_owned\(\)\);',
     f'pub static ref APP_NAME: RwLock<String> = RwLock::new("{APP_NAME}".to_owned());'),
]
for pattern, replacement in rules:
    src, n = re.subn(pattern, replacement, src, count=1)
    if n != 1:
        fail(f"pattern not found in {CONFIG}: {pattern}. RustDesk changed this file; update wk/ci_patch.py.")
CONFIG.write_text(src, encoding="utf-8")
print(f"WK Remote patch applied: server={server}, app name={APP_NAME}, key=***")
