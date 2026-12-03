"""Gera docs/MAPA-DO-CODIGO.md: cada pasta e ficheiro do código com a sua função.

A descrição vem da primeira linha do comentário no topo de cada ficheiro (docstring),
por isso o mapa nunca fica desatualizado:  python tools/mapa_do_codigo.py
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "MAPA-DO-CODIGO.md"


def first_line(path: Path) -> str:
    try:
        doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
    except SyntaxError:
        return ""
    return doc.strip().split("\n")[0]


def main() -> None:
    lines = ["# Mapa do código", "",
             "Gerado por `python tools/mapa_do_codigo.py` a partir do comentário no topo de cada ficheiro.",
             "Para saber onde mexer numa coisa concreta, veja também a tabela \"Onde mudar o quê\" em "
             "[ARQUITETURA.md](ARQUITETURA.md).", ""]
    for folder in sorted({p.parent for p in (ROOT / "broadsport").rglob("*.py") if "__pycache__" not in p.parts}):
        rel = folder.relative_to(ROOT)
        init = folder / "__init__.py"
        desc = first_line(init) if init.exists() else ""
        lines += [f"## `{rel.as_posix()}/`", ""]
        if desc:
            lines += [desc, ""]
        lines += ["| Ficheiro | Para que serve |", "|---|---|"]
        for f in sorted(folder.glob("*.py")):
            if f.name == "__init__.py":
                continue
            lines.append(f"| `{f.name}` | {first_line(f).replace('|', '/')} |")
        lines.append("")
    lines += ["## Outras pastas", "",
              "| Pasta | Conteúdo |", "|---|---|",
              "| `tests/` | Testes automáticos, uma pasta por área (`core`, `tennis`, `team`, `tracking`). Correr: `pytest -q` |",
              "| `tools/` | Ferramentas: pré-visualizar grafismos, gerar o ícone, gerar este mapa |",
              "| `themes/` | Temas do grafismo (cores, letra, posições) em JSON |",
              "| `config/` | Configuração editável sem mexer no código (ex.: endereços da ATP) |",
              "| `packaging/` | Criar o .exe (PyInstaller) e o instalador (Inno Setup) |",
              "| `docs/` | Documentação |",
              "| `.github/workflows/` | Testes e publicação automática das versões |", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("->", OUT)


if __name__ == "__main__":
    main()
