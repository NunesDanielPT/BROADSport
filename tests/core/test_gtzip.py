"""Importar títulos do vMix (.gtzip). O ficheiro de teste é gerado aqui, à imagem de um
cartão de estatísticas de jogador (camadas NOME, PAÍS, IDADE, ... e uma imagem de fundo)."""

import io
import os
import zipfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication  # noqa: E402

from broadsport.overlays.templates import TemplateOverlay, fill_fields, import_gtzip, layer_state  # noqa: E402

FIELDS = [("NOME", "NUNO BORGES", 300, 395), ("PAÍS", "PORTUGAL", 400, 458), ("IDADE", "25", 400, 496),
          ("NASCIDO EM", "1997", 400, 534), ("ALTURA", "185cm", 400, 572), ("PESO", "78kg", 400, 610),
          ("RANKING", "94", 400, 680), ("PROF. DESDE", "2019", 400, 718), ("TREINADOR", "RUI MACHADO", 380, 756)]


def make_gtzip(path):
    from PIL import Image

    texts = "\n".join(
        f'<TextBlock Name="{n}" Dimensions="160,36,0" Location="{x},{y},0" Text="{t}" FontFamily="Agency FB" '
        f'FontSize="32" FontWeight="Bold" TextAlign="Right" VerticalAlign="Center" TextEffect="Uppercase">'
        f'<TextBlock.Fill><Brush Color="#FFFFFFFF" /></TextBlock.Fill></TextBlock>'
        for n, t, x, y in FIELDS)
    doc = f'''<?xml version="1.0" encoding="utf-16"?>
<Composition Width="1920" Height="1080">
  <Layer Name="Layer1" Dimensions="1920,1080,0" Locked="False">
    <Layer.Composition>
      <Composition Width="1920" Height="1080">
        <Image Name="Image1" Dimensions="425,520,0" Location="165,318,0" SizeMode="Stretch">
          <Image.Bitmap><Bitmap Source="aaaa\\fundo.png" /></Image.Bitmap>
        </Image>
        <Rectangle Name="Barra" Dimensions="20,520,0" Location="165,318,0" Style="Square" DataFlags="None">
          <Rectangle.Fill><Brush Color="#FFFFE600" /></Rectangle.Fill>
        </Rectangle>
        {texts}
      </Composition>
    </Layer.Composition>
  </Layer>
  <Storyboard>
    <Storyboard.Animations>
      <Reveal Object="Image1" Duration="0.5" Interpolation="CubicEasingIn" Direction="Left" />
      <Fly Object="Barra" Duration="0.4" Interpolation="CubicEasingIn" Direction="Bottom" />
      <Fade Object="NOME" Delay="0.4" Duration="0.3" />
      <Fade Object="Layer1" Delay="0.2" Duration="0.5" />
      <Fade Object="Image1" Delay="8" Duration="0.5" Reverse="True" />
    </Storyboard.Animations>
  </Storyboard>
  <Storyboard Type="TransitionOut">
    <Storyboard.Animations>
      <Fade Object="Layer1" Duration="0.3" />
    </Storyboard.Animations>
  </Storyboard>
</Composition>'''
    res = ('<resources><resource filename="aaaa\\fundo.png"><source guid="1111-2222">aaaa\\fundo.png</source>'
           '</resource></resources>')
    img = io.BytesIO()
    Image.new("RGBA", (425, 520), (30, 30, 30, 240)).save(img, "PNG")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("document.xml", b"\xff\xfe" + doc.encode("utf-16-le"))
        z.writestr("resources.xml", res)
        z.writestr("1111-2222", img.getvalue())
        z.writestr("[Content_Types].xml", "<Types/>")


@pytest.fixture(scope="module", autouse=True)
def qapp(tmp_path_factory):
    os.environ["BROADSPORT_DATA"] = str(tmp_path_factory.mktemp("data"))
    return QGuiApplication.instance() or QGuiApplication([])


def test_import_player_stats_card(tmp_path):
    path = tmp_path / "stats PLAYER.gtzip"
    make_gtzip(path)
    rep = import_gtzip(path, sport="tennis")
    t = rep.template
    by = {ly.id: ly for ly in t.layers}
    # imagem extraída do ZIP
    assert by["image1"].type == "image" and (t.folder / by["image1"].src).exists()
    assert by["image1"].keep_aspect is False
    # nomes conhecidos ligados sozinhos aos dados do jogador; texto original como valor por defeito
    assert by["nome"].text == "{player.name}" and by["nome"].fallback == "NUNO BORGES"
    assert by["pais"].text == "{player.country_name}"
    assert by["altura"].text == "{player.height_cm}cm"
    assert by["peso"].text == "{player.weight_kg}kg"
    assert by["nascido_em"].text == "{player.birth_year}"
    assert by["prof_desde"].text == "{player.turned_pro}"
    assert by["treinador"].text == "{player.coach}"
    assert by["ranking"].text == "{player.ranking}"
    assert by["nome"].uppercase and by["nome"].align == "right" and by["nome"].font == "Agency FB"
    assert by["nome"].weight == 700 and by["nome"].color == "#FFFFFFFF"
    # animações: a da própria camada + a da Layer1 juntam-se
    assert by["image1"].anim_in["effect"] == "wipe_left+fade"
    assert by["barra"].anim_in["effect"] == "fly_bottom+fade"
    assert by["nome"].anim_in["delay"] == 0.2 and by["nome"].anim_in["duration"] == 0.5
    assert by["image1"].auto_out and by["image1"].auto_out["delay"] == 8
    assert by["peso"].anim_out["effect"] == "fade" and by["peso"].anim_out["duration"] == 0.3
    assert "player.name" in rep.fields
    # o original fica guardado
    assert (t.folder / "original.gtzip").exists()


def test_fallback_and_values(tmp_path):
    path = tmp_path / "card.gtzip"
    make_gtzip(path)
    t = import_gtzip(path, "card", sport="tennis").template
    alt = next(ly for ly in t.layers if ly.id == "altura")
    assert fill_fields(alt.text, {}, alt.fallback) == "185cm"                       # sem jogador: texto do vMix
    assert fill_fields(alt.text, {"player.height_cm": 183}, alt.fallback) == "183cm"
    img = next(ly for ly in t.layers if ly.id == "image1")
    assert layer_state(img, 9.0, None)[0] == 0.0                                    # saiu sozinha aos 8 s
    ov = TemplateOverlay(t)
    assert ov.template.in_duration() == pytest.approx(0.7)


def test_rejects_other_zip(tmp_path):
    p = tmp_path / "x.gtzip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("a.txt", "x")
    with pytest.raises(ValueError):
        import_gtzip(p)
