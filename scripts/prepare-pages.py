"""Prepare the committed DenteArte export for GitHub Pages."""
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree
import base64
import json
import re
import shutil


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "_site"
ASSETS = ROOT / "assets" / "runtime"
BASE_URL = "https://www.dentearte.com.br/"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"


def canonical_url(filename: str) -> str:
    return BASE_URL + ("" if filename == "index.html" else quote(filename))


def dentist_json_ld() -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "Dentist",
        "@id": BASE_URL + "#clinica",
        "name": "DenteArte Odontologia",
        "url": BASE_URL,
        "telephone": "+5511973125799",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "Avenida Paulista, 726, Conjunto 103, 1º andar",
            "addressLocality": "São Paulo",
            "addressRegion": "SP",
            "postalCode": "01310-100",
            "addressCountry": "BR",
        },
    }
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"


def add_whatsapp_shortcut(html: str) -> str:
    # Reuse the footer's number and greeting, including on the 404 page.
    footer = html.partition('<footer class="footer">')[2]
    link = re.search(r'href="(https://wa\.me/\d+(?:\?[^"]*)?)"', footer)
    actions = re.search(r'<nav class="mobile-actions"[^>]*>.*?(?=</nav>)', html, re.S)
    if not link or not actions:
        raise ValueError("Missing WhatsApp link or contact navigation in the site export.")

    shortcut = (
        f'  <a class="whatsapp-shortcut" href="{link[1]}" target="_blank" rel="noopener noreferrer" '
        'aria-label="Conversar com a DenteArte pelo WhatsApp (abre em nova aba)" '
        'title="Conversar pelo WhatsApp">'
        '<img src="/assets/runtime/whatsapp.svg" width="32" height="32" alt=""></a>\n'
    )
    html = html[:actions.end()] + shortcut + html[actions.end():]
    return html.replace(
        "</head>", '  <link rel="stylesheet" href="/assets/runtime/whatsapp.css">\n</head>', 1
    )


def add_measurement(html: str) -> str:
    notice = """
<aside id="da-consent" aria-label="Preferências de medição" tabindex="-1" hidden>
  <div class="wrap">
    <p>Podemos usar cookies do Google Analytics para medir visitas e cliques no WhatsApp?
    A escolha é opcional e não afeta o atendimento. <a href="/privacidade.html">Privacidade</a></p>
    <div class="da-options">
      <button type="button" id="da-reject">Recusar</button>
      <button type="button" id="da-accept">Permitir</button>
    </div>
  </div>
</aside>"""
    privacy = """
<p>Se você permitir, usamos o Google Analytics para contar visitas e cliques no WhatsApp.
O Google pode processar identificadores de cookies e dados técnicos do dispositivo.
Medimos o canal de entrada, o código da campanha e a posição do botão. O evento não inclui
o conteúdo da mensagem, o telefone, a busca, o tratamento escolhido ou o endereço completo do link.
Não usamos esses eventos para personalizar anúncios.</p>
<p>Sua escolha e os cookies de medição têm validade de até 180 dias neste navegador.
Após a permissão, os códigos de origem ficam na aba por até 30 minutos de inatividade.
Para mudar sua escolha, use “Preferências de medição” no rodapé.
Recusar não impede o contato com a clínica.
<a class="text-link" href="https://policies.google.com/technologies/partner-sites?hl=pt-BR"
target="_blank" rel="noopener noreferrer">Como o Google usa os dados</a>.</p>"""
    html = html.replace(
        "</head>",
        '  <link rel="stylesheet" href="/assets/runtime/medicao.css">\n'
        '  <script defer src="/assets/runtime/medicao.js"></script>\n</head>', 1
    )
    html = html.replace("</header>", "</header>" + notice, 1)
    html = html.replace(
        '<a id="privacy-open"',
        '<button type="button" id="da-settings" aria-controls="da-consent" hidden>'
        'Preferências de medição</button><a id="privacy-open"', 1
    )
    return html.replace(
        "<p>Não há ferramentas de publicidade, análise de visitas, mapas incorporados ou reprodução automática de vídeos.",
        privacy + "<p>Não há mapas incorporados ou reprodução automática de vídeos."
    )


def prepare_html(source: Path) -> str:
    html = source.read_text(encoding="utf-8")
    html = html.replace("https://www.dentearte.com/", BASE_URL).replace(
        "Cerqueira César · São Paulo — SP", "Bela Vista · São Paulo — SP · CEP 01310-100"
    )
    html = re.sub(r'\s*<p class="review-note">[^<]*</p>', "", html)
    html = add_whatsapp_shortcut(html)
    html = add_measurement(html)
    if source.name == "404.html":
        return html

    html = html.replace(
        '<meta name="robots" content="noindex, nofollow">',
        '<meta name="robots" content="index, follow">',
    )
    url = canonical_url(source.name)
    metadata = []
    if '<link rel="canonical"' not in html:
        metadata.append(f'<link rel="canonical" href="{url}">')
    if '<meta property="og:url"' not in html:
        metadata.append(f'<meta property="og:url" content="{url}">')
    if source.name == "index.html" and 'application/ld+json' not in html:
        metadata.append(dentist_json_ld())
    if metadata:
        html = html.replace("</head>", "\n  " + "\n  ".join(metadata) + "\n</head>", 1)
    return html


def write_sitemap(pages: list[Path]) -> None:
    urlset = ElementTree.Element("urlset", xmlns=SITEMAP_NAMESPACE)
    for page in pages:
        if page.name != "404.html":
            url = ElementTree.SubElement(urlset, "url")
            ElementTree.SubElement(url, "loc").text = canonical_url(page.name)
    ElementTree.indent(urlset)
    ElementTree.ElementTree(urlset).write(
        OUTPUT / "sitemap.xml", encoding="utf-8", xml_declaration=True
    )


def prepare_pages() -> None:
    if not (ROOT / "index.html").is_file() or not ASSETS.is_dir():
        raise ValueError("The committed export must include index.html and assets/runtime.")

    OUTPUT.mkdir()
    shutil.copytree(ASSETS, OUTPUT / "assets" / "runtime")
    # A fonte do vídeo do Spa fica em texto. O site serve apenas o MP4.
    video_source = ROOT / "media" / "spa-odontologico.mp4.b64"
    video_target = OUTPUT / "assets" / "runtime" / "spa-odontologico.mp4"
    video_data = b"".join(video_source.read_bytes().splitlines())
    video_target.write_bytes(base64.b64decode(video_data, validate=True))

    pages = sorted(ROOT.glob("*.html"))
    for source in pages:
        (OUTPUT / source.name).write_text(prepare_html(source), encoding="utf-8")

    write_sitemap(pages)
    (OUTPUT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}sitemap.xml\n", encoding="utf-8"
    )


if __name__ == "__main__":
    prepare_pages()
