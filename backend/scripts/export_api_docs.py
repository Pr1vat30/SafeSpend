"""Exports the API documentation to `docs/api/` (CLO-01).

Run from `backend/`:  uv run python -m scripts.export_api_docs

- `docs/api/openapi.json`: the OpenAPI schema served at /openapi.json
- `docs/api/README.md`: a readable reference of every endpoint, grouped by tag
"""

import json
from pathlib import Path

from app.main import app

OUT = Path(__file__).resolve().parents[2] / "docs" / "api"


def _resolve(schema: dict, root: dict) -> str:
    ref = schema.get("$ref")
    if ref:
        return ref.rsplit("/", 1)[-1]
    if schema.get("type") == "array" and "items" in schema:
        return f"list[{_resolve(schema['items'], root)}]"
    return schema.get("type", "—")


def markdown(spec: dict) -> str:
    lines = [
        f"# {spec['info']['title']} — riferimento delle API (v{spec['info']['version']})",
        "",
        "_Generato da `backend/scripts/export_api_docs.py`: non modificare a mano._",
        "",
        spec["info"]["description"].strip(),
        "",
        "## Indice",
        "",
    ]
    by_tag: dict[str, list[tuple[str, str, dict]]] = {}
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            by_tag.setdefault(op.get("tags", ["Altro"])[0], []).append((method.upper(), path, op))
    order = [t["name"] for t in spec.get("tags", [])] + sorted(by_tag)
    tags = [t for i, t in enumerate(order) if t in by_tag and t not in order[:i]]
    descriptions = {t["name"]: t.get("description", "") for t in spec.get("tags", [])}
    for tag in tags:
        lines.append(f"- [{tag}](#{tag.lower().replace(' ', '-')}) — {descriptions.get(tag, '')}")
    for tag in tags:
        lines += ["", f"## {tag}", "", descriptions.get(tag, ""), ""]
        for method, path, op in by_tag[tag]:
            auth = " 🔒" if op.get("security") else ""
            lines += [f"### `{method} {path}`{auth}", ""]
            lines += [op.get("description", "").strip(), ""]
            params = op.get("parameters", [])
            if params:
                lines.append(
                    "**Parametri:** "
                    + ", ".join(
                        f"`{p['name']}` ({p['in']}{', obbligatorio' if p.get('required') else ''})"
                        for p in params
                    )
                )
                lines.append("")
            body = op.get("requestBody", {}).get("content", {}).get("application/json")
            if body:
                lines += [f"**Corpo:** `{_resolve(body['schema'], spec)}`", ""]
            lines += ["| Codice | Descrizione |", "|---|---|"]
            for code, resp in sorted(op["responses"].items()):
                text = resp.get("description", "").replace("\n", " ")
                lines.append(f"| {code} | {text} |")
            lines.append("")
    return "\n".join(lines) + "\n"


def main() -> None:
    spec = app.openapi()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "openapi.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (OUT / "README.md").write_text(markdown(spec), encoding="utf-8")
    print(f"Documentazione esportata in {OUT}")


if __name__ == "__main__":
    main()
