"""Tutorial: todos os tópicos existem e as imagens que referem também."""

import re


def test_every_topic_and_image_exists():
    from broadsport import help as h

    files = h.all_files()
    assert len(files) >= 10
    for name in files:
        text = (h.help_dir() / "content" / name).read_text(encoding="utf-8")
        assert text.startswith("# ")
        for img in re.findall(r"\]\((img/[^)]+)\)", text):
            assert (h.help_dir() / img).exists(), f"{name}: falta {img}"


def test_tutorial_dialog_opens_topic():
    from broadsport.ui.tutorial import TutorialDialog

    d = TutorialDialog(None, "13-tenis-testes.md")
    assert "mil ciclos" in d.browser.view.toPlainText()
    d.browser.open_topic("20-tenis-correcoes.md")
    assert "LOGS" in d.browser.view.toPlainText()
