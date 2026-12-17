"""Check local images and public project links without a GitHub token."""

from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
readme = (root / "README.md").read_text(encoding="utf-8")
images = set(re.findall(r'(?:src|srcset)="(assets/[^"]+)"', readme))
if not images:
    raise SystemExit("No local artwork in the README")

for image in sorted(images):
    path, _, fragment = image.partition("#")
    svg = ElementTree.parse(root / path)
    if fragment and not any(node.get("id") == fragment for node in svg.iter()):
        raise SystemExit(f"Missing SVG fragment in {image}")
    print(f"OK  {image}")

charts = {f"assets/stats/{name}{suffix}.svg"
          for name in ("overview", "activity") for suffix in ("", "-small")}
if not charts.issubset(images) or not (root / "assets/stats/README.md").is_file():
    raise SystemExit("Incomplete statistics snapshot")

# Check only public project pages. Some publishers and social sites block bots.
urls = set(re.findall(r"\]\((https://github\.com/saislamb97/[^)\s]+)\)", readme))
if not urls:
    raise SystemExit("No project links in the README")

for url in sorted(urls):
    subprocess.run(
        [
            "curl", "--fail", "--silent", "--show-error", "--location",
            "--proto", "=https", "--retry", "2", "--max-time", "25",
            "--output", "/dev/null", url,
        ],
        check=True,
    )
    print(f"OK  {url}")
