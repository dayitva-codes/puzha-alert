"""Makes the public website in site/ from the same facts, drafts and screens as the full app."""
import json
import shutil
from pathlib import Path

import pypdfium2

from app import SAMPLES, sample_reading

HERE = Path(__file__).parent
CSP = ("default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


def build(out=HERE / "site"):
    if out.exists():
        shutil.rmtree(out)
    (out / "api").mkdir(parents=True)
    shutil.copytree(HERE / "static", out / "public" / "static")
    shutil.copy(HERE / "static" / "index.html", out / "public" / "index.html")
    (out / "public" / "static" / "index.html").unlink()
    for f in (HERE / "facts.py", HERE / "drafts.py", HERE / "public_version" / "index.py"):
        shutil.copy(f, out / "api" / f.name)
    for name in ("setup", "act"):  # Vercel gives each address its own file
        (out / "api" / f"{name}.py").write_text(
            "import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).parent))\nfrom index import app\n", "utf-8")
    orders = {}
    for p in sorted(SAMPLES.glob("*.json")):
        s = json.loads(p.read_text("utf-8"))
        doc = pypdfium2.PdfDocument(p.with_suffix(".pdf"))
        pages = []
        folder = out / "public" / "orders" / p.stem
        folder.mkdir(parents=True)
        for n, pg in enumerate(doc, 1):
            w, h = pg.get_size()
            img = pg.render(scale=min(1400 / w, 1900 / h)).to_pil().convert("RGB")
            img.save(folder / f"p{n}.jpg", quality=80)
            pages.append(img)
        facts = sample_reading(s, pages)
        for key, f in facts.items():
            for i, place in enumerate(f["places"]):
                img = pages[place["page"] - 1]
                top = max(0, int(place["top"] * img.height) - 6)
                bottom = min(img.height, max(top + 20, int(place["bottom"] * img.height) + 6))
                img.crop((int(img.width * 0.06), top, int(img.width * 0.96), bottom)).save(folder / f"{key}-{i}.jpg", quality=88)
        orders[p.stem] = {"title": s["title"], "about": s["about"], "sha256": s["sha256"], "pages": len(pages), "facts": facts}
    (out / "api" / "orders.json").write_text(json.dumps(orders, ensure_ascii=False), "utf-8")
    (out / "requirements.txt").write_text("fastapi==0.170.1\n", "utf-8")
    (out / "vercel.json").write_text(json.dumps({
        "functions": {"api/*.py": {"includeFiles": "api/**"}},
        "headers": [{"source": "/(.*)", "headers": [
            {"key": "Content-Security-Policy", "value": CSP}, {"key": "X-Content-Type-Options", "value": "nosniff"},
            {"key": "Referrer-Policy", "value": "no-referrer"}]}],
    }, indent=1), "utf-8")
    return out


if __name__ == "__main__":
    out = build()
    print(out, round(sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6, 1), "MB")
