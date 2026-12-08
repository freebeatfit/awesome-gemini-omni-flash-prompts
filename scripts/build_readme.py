#!/usr/bin/env python3
import argparse
import re
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import urlencode

try:
    from .sync import CATEGORIES, ROOT, read_local, write_if_changed
except ImportError:
    from sync import CATEGORIES, ROOT, read_local, write_if_changed

TOOL = "https://freebeat.ai/gemini-omni-flash-ai-video-generator"
REPO = "https://github.com/freebeatfit/awesome-gemini-omni-flash-prompts"
OFFICIAL_BLOG = "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/"
OFFICIAL_BLOG_1_2 = "https://blog.google/innovation-and-ai/technology/developers-tools/introducing-gemini-omni-1-2-flash/"
README_LIMIT = 512_000


@dataclass(frozen=True)
class Labels:
    language: str
    counts: str
    make: str
    intro: str
    comparison: str
    columns: tuple
    rows: tuple
    contents: str
    categories: tuple
    prompt: str
    full_prompt: str
    try_it: str
    skill: str
    skill_text: str
    add: str
    issue: str
    pull_request: str
    star: str
    credits: str
    credit_text: str


LABELS = {
    "en": Labels(
        "English",
        "{prompts} prompts from {creators} creators, updated daily",
        "Make one now",
        "Google DeepMind’s **Gemini Omni 1.2 Flash** generates and edits video with **native sound, continuous camera motion, and 1080p/4K upscaling** — up to 15 seconds on Google’s API, and **3 to 10 seconds on Freebeat** as **Gemini Omni Flash 1.2**.",
        "Copy a prompt vs. one click on Freebeat",
        ("Copy a prompt", "Open it in Freebeat"),
        (
            ("Prompt", "Copy, paste, adjust", "Already filled in, press create"),
            ("References", "Find a tool that takes them", "Up to 6 reference images, first & last frame, video edit"),
            ("Frame", "Set it yourself", "16:9 · 9:16 · 360p to 4K · extend & upscale"),
            ("Music video", "Edit it yourself", "Turn any song into one with native sound"),
            ("Start", "New account at every tool", "Up to **1,300 free credits**"),
        ),
        "Contents",
        ("Music Videos & Performance", "Action & Adventure", "Short Films", "Animation & Fantasy",
         "Ads & Fashion", "Dialogue & Comedy", "Everyday Life", "Camera Moves & Effects", "More"),
        "Prompt", "Read the full prompt", "Try on Freebeat",
        "Install as a skill", "Use these prompts in Claude Code or Codex.",
        "Add a prompt", "Submit an issue", "Open a pull request",
        "Star this repo to find it again.",
        "Credits",
        f"Prompts and previews belong to the creators linked on each entry. Official examples are credited to [Google DeepMind]({OFFICIAL_BLOG}) ([Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})).",
    ),
    "pt": Labels(
        "Português",
        "{prompts} prompts de {creators} criadores, com atualização diária",
        "Crie um vídeo agora",
        "O **Gemini Omni 1.2 Flash** do Google DeepMind gera e edita vídeos com **áudio nativo, câmera contínua e upscale para 1080p/4K** — até 15 segundos na API do Google e **3 a 10 segundos no Freebeat** como **Gemini Omni Flash 1.2**.",
        "Copiar um prompt ou abrir com um clique no Freebeat",
        ("Copie um prompt", "Abra no Freebeat"),
        (
            ("Prompt", "Copie, cole e ajuste", "Já preenchido, é só clicar em criar"),
            ("Referências", "Encontre uma ferramenta que aceite", "Até 6 imagens de referência, primeiro e último quadro, edição de vídeo"),
            ("Formato", "Configure você mesmo", "16:9 · 9:16 · 360p a 4K · estender e upscale"),
            ("Videoclipe", "Edite você mesmo", "Transforme qualquer música em um com áudio nativo"),
            ("Início", "Uma conta nova em cada ferramenta", "Até **1.300 créditos grátis**"),
        ),
        "Índice",
        ("Videoclipes e performances", "Ação e aventura", "Curtas-metragens", "Animação e fantasia",
         "Publicidade e moda", "Diálogo e comédia", "Cotidiano", "Movimentos de câmera e efeitos", "Mais"),
        "Prompt", "Leia o prompt completo", "Experimente no Freebeat",
        "Instale como skill", "Use estes prompts no Claude Code ou no Codex.",
        "Adicione um prompt", "Abra uma issue", "Abra um pull request",
        "Dê uma estrela ao repositório para encontrá-lo de novo.",
        "Créditos",
        f"Os prompts e as prévias pertencem aos criadores citados em cada item. Exemplos oficiais são creditados ao [Google DeepMind]({OFFICIAL_BLOG}) ([Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})).",
    ),
    "es": Labels(
        "Español",
        "{prompts} prompts de {creators} creadores, con actualizaciones diarias",
        "Crea un vídeo ahora",
        "**Gemini Omni 1.2 Flash** de Google DeepMind genera y edita vídeo con **sonido nativo, cámara continua y escalado a 1080p/4K** — hasta 15 segundos en la API de Google y **de 3 a 10 segundos en Freebeat** como **Gemini Omni Flash 1.2**.",
        "Copiar un prompt o abrirlo en Freebeat con un clic",
        ("Copia un prompt", "Ábrelo en Freebeat"),
        (
            ("Prompt", "Copia, pega y ajusta", "Ya rellenado, pulsa crear"),
            ("Referencias", "Busca una herramienta que las acepte", "Hasta 6 imágenes de referencia, primer y último fotograma, edición de vídeo"),
            ("Formato", "Ajústalo tú mismo", "16:9 · 9:16 · 360p a 4K · extender y escalar"),
            ("Videoclip", "Edítalo tú mismo", "Convierte cualquier canción en uno con sonido nativo"),
            ("Inicio", "Cuenta nueva en cada herramienta", "Hasta **1.300 créditos gratis**"),
        ),
        "Índice",
        ("Videoclips y actuaciones", "Acción y aventura", "Cortometrajes", "Animación y fantasía",
         "Publicidad y moda", "Diálogo y comedia", "Vida cotidiana", "Movimientos de cámara y efectos", "Más"),
        "Prompt", "Lee el prompt completo", "Pruébalo en Freebeat",
        "Instala la skill", "Usa estos prompts en Claude Code o Codex.",
        "Añade un prompt", "Abre una issue", "Abre un pull request",
        "Dale una estrella al repositorio para volver a encontrarlo.",
        "Créditos",
        f"Los prompts y las imágenes pertenecen a los creadores enlazados en cada entrada. Los ejemplos oficiales pertenecen a [Google DeepMind]({OFFICIAL_BLOG}) ([Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})).",
    ),
    "ja": Labels(
        "日本語",
        "{creators} 人のクリエイターによる {prompts} 件のプロンプトを毎日更新",
        "今すぐ動画を作る",
        "Google DeepMind の **Gemini Omni 1.2 Flash** は、**ネイティブ音声・連続カメラワーク・1080p/4K アップスケール**に対応した動画生成・編集モデルです。Google API では最長 15 秒、**Freebeat では Gemini Omni Flash 1.2 として 3〜10 秒**で生成できます。",
        "プロンプトをコピーするか、Freebeat でワンクリック",
        ("プロンプトをコピー", "Freebeat で開く"),
        (
            ("プロンプト", "コピーして貼り付け、微調整", "入力済み、作成を押すだけ"),
            ("参照素材", "対応するツールを探す", "最大 6 枚の参照画像・開始/終了フレーム・動画編集"),
            ("画面比率", "自分で設定", "16:9 · 9:16 · 360p〜4K · 延長とアップスケール"),
            ("ミュージックビデオ", "自分で編集", "どんな曲も音声付きのミュージックビデオに"),
            ("始め方", "ツールごとにアカウント作成", "最大 **1,300 無料クレジット**"),
        ),
        "目次",
        ("ミュージックビデオ・パフォーマンス", "アクション・冒険", "短編映画", "アニメ・ファンタジー",
         "広告・ファッション", "会話・コメディ", "日常", "カメラワーク・エフェクト", "その他"),
        "プロンプト", "プロンプト全文を見る", "Freebeat で試す",
        "スキルとしてインストール", "Claude Code や Codex でプロンプトを活用できます。",
        "プロンプトを追加", "Issue を作成", "プルリクエストを作成",
        "また見つけられるように、このリポジトリにスターを付けてください。",
        "クレジット",
        f"プロンプトとプレビューは各項目に記載したクリエイターのものです。公式サンプルは [Google DeepMind]({OFFICIAL_BLOG})（[Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})）に帰属します。",
    ),
    "ko": Labels(
        "한국어",
        "크리에이터 {creators}명의 프롬프트 {prompts}개, 매일 업데이트",
        "지금 영상 만들기",
        "Google DeepMind의 **Gemini Omni 1.2 Flash**는 **네이티브 사운드, 연속 카메라 움직임, 1080p/4K 업스케일**로 영상을 생성·편집합니다. Google API에서는 최대 15초, **Freebeat에서는 Gemini Omni Flash 1.2로 3~10초** 영상을 만들 수 있습니다.",
        "프롬프트 복사 또는 Freebeat에서 원클릭",
        ("프롬프트 복사", "Freebeat에서 열기"),
        (
            ("프롬프트", "복사, 붙여넣기, 수정", "이미 입력됨, 생성만 클릭"),
            ("참조 자료", "지원하는 도구 직접 찾기", "최대 6개 참조 이미지, 첫/끝 프레임, 영상 편집"),
            ("화면 비율", "직접 설정", "16:9 · 9:16 · 360p~4K · 연장 및 업스케일"),
            ("뮤직비디오", "직접 편집", "어떤 곡이든 네이티브 사운드 뮤직비디오로"),
            ("시작", "도구마다 새 계정 만들기", "최대 **1,300 무료 크레딧**"),
        ),
        "목차",
        ("뮤직비디오와 공연", "액션과 모험", "단편 영화", "애니메이션과 판타지",
         "광고와 패션", "대화와 코미디", "일상", "카메라 움직임과 효과", "기타"),
        "프롬프트", "전체 프롬프트 보기", "Freebeat에서 사용해 보기",
        "스킬 설치", "Claude Code나 Codex에서 이 프롬프트를 사용하세요.",
        "프롬프트 추가", "이슈 등록", "풀 리퀘스트 열기",
        "다시 찾을 수 있도록 저장소에 별을 남겨 주세요.",
        "크레딧",
        f"프롬프트와 미리보기는 각 항목에 링크된 크리에이터의 것입니다. 공식 예제는 [Google DeepMind]({OFFICIAL_BLOG})([Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})) 출처입니다.",
    ),
    "de": Labels(
        "Deutsch",
        "{prompts} Prompts von {creators} Kreativen, täglich aktualisiert",
        "Jetzt ein Video erstellen",
        "**Gemini Omni 1.2 Flash** von Google DeepMind erstellt und bearbeitet Videos mit **nativem Ton, flüssigen Kamerafahrten und 1080p/4K-Upscaling** — bis zu 15 Sekunden über die Google-API und **3 bis 10 Sekunden auf Freebeat** als **Gemini Omni Flash 1.2**.",
        "Prompt kopieren oder mit einem Klick in Freebeat öffnen",
        ("Prompt kopieren", "In Freebeat öffnen"),
        (
            ("Prompt", "Kopieren, einfügen, anpassen", "Schon ausgefüllt, auf Erstellen klicken"),
            ("Referenzen", "Ein Tool finden, das sie annimmt", "Bis zu 6 Referenzbilder, Start- & Endframe, Videobearbeitung"),
            ("Format", "Selbst einstellen", "16:9 · 9:16 · 360p bis 4K · Verlängern & Upscaling"),
            ("Musikvideo", "Selbst schneiden", "Aus jedem Song eins mit nativem Ton machen"),
            ("Start", "Neues Konto bei jedem Tool", "Bis zu **1.300 Gratis-Credits**"),
        ),
        "Inhalt",
        ("Musikvideos und Auftritte", "Action und Abenteuer", "Kurzfilme", "Animation und Fantasy",
         "Werbung und Mode", "Dialog und Komödie", "Alltag", "Kamerafahrten und Effekte", "Mehr"),
        "Prompt", "Ganzen Prompt lesen", "In Freebeat ausprobieren",
        "Als Skill installieren", "Nutze diese Prompts in Claude Code oder Codex.",
        "Prompt hinzufügen", "Issue erstellen", "Pull Request öffnen",
        "Gib dem Repository einen Stern, damit du es wiederfindest.",
        "Danksagung",
        f"Prompts und Vorschaubilder gehören den verlinkten Kreativen. Offizielle Beispiele stammen von [Google DeepMind]({OFFICIAL_BLOG}) ([Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})).",
    ),
    "fr": Labels(
        "Français",
        "{prompts} prompts de {creators} créateurs, avec une mise à jour quotidienne",
        "Créez une vidéo maintenant",
        "**Gemini Omni 1.2 Flash** de Google DeepMind génère et modifie des vidéos avec **son natif, mouvements de caméra continus et mise à l’échelle 1080p/4K** — jusqu’à 15 secondes via l’API Google et **3 à 10 secondes sur Freebeat** sous le nom **Gemini Omni Flash 1.2**.",
        "Copier un prompt ou l’ouvrir en un clic dans Freebeat",
        ("Copiez un prompt", "Ouvrez-le dans Freebeat"),
        (
            ("Prompt", "Copiez, collez, ajustez", "Déjà rempli, cliquez sur créer"),
            ("Références", "Trouvez un outil qui les accepte", "Jusqu’à 6 images de référence, 1re et dernière image, édition vidéo"),
            ("Format", "Réglez-le vous-même", "16:9 · 9:16 · 360p à 4K · extension et upscale"),
            ("Clip musical", "Montez-le vous-même", "Transformez n’importe quelle chanson en clip avec son natif"),
            ("Départ", "Un nouveau compte sur chaque outil", "Jusqu’à **1 300 crédits gratuits**"),
        ),
        "Sommaire",
        ("Clips musicaux et performances", "Action et aventure", "Courts métrages", "Animation et fantastique",
         "Publicité et mode", "Dialogue et comédie", "Vie quotidienne", "Mouvements de caméra et effets", "Autres"),
        "Prompt", "Lire le prompt complet", "Essayer sur Freebeat",
        "Installer comme skill", "Utilisez ces prompts dans Claude Code ou Codex.",
        "Ajouter un prompt", "Ouvrir une issue", "Ouvrir une pull request",
        "Ajoutez une étoile au dépôt pour le retrouver.",
        "Crédits",
        f"Les prompts et aperçus appartiennent aux créateurs cités. Les exemples officiels sont crédités à [Google DeepMind]({OFFICIAL_BLOG}) ([Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})).",
    ),
    "zh-CN": Labels(
        "简体中文",
        "收录 {creators} 位创作者的 {prompts} 条提示词，每日更新",
        "现在就做一支视频",
        "Google DeepMind 的 **Gemini Omni 1.2 Flash** 支持生成与对话式编辑视频，**自带原生音频、连续运镜与 1080p/4K 超分**——Google API 最长原生 15 秒，在 **Freebeat** 上作为 **Gemini Omni Flash 1.2** 支持 **3 到 10 秒**直接生成。",
        "复制提示词，还是一键打开 Freebeat",
        ("复制提示词", "在 Freebeat 打开"),
        (
            ("提示词", "复制、粘贴、自己调", "已填好，直接点生成"),
            ("参考素材", "自己找支持它们的工具", "最多 6 张参考图、首尾帧、视频编辑"),
            ("画面比例", "自己设置", "16:9 · 9:16 · 360p 至 4K · 延长与超分"),
            ("音乐视频", "自己剪辑", "任意歌曲都能做成带原生音效的 MV"),
            ("开始", "每个工具都要重注册账号", "最高领 **1,300 免费积分**"),
        ),
        "目录",
        ("音乐视频与表演", "动作与冒险", "剧情短片", "动画与奇幻",
         "广告与时尚", "对白与喜剧", "日常生活", "运镜与特效", "更多"),
        "提示词", "阅读完整提示词", "在 Freebeat 试做",
        "安装为技能", "在 Claude Code 或 Codex 中使用这些提示词。",
        "提交提示词", "提交 Issue", "发起 Pull Request",
        "给仓库点个 Star，下次直接找到。",
        "鸣谢",
        f"提示词和预览图归每条所链接的创作者所有。官方示例归属 [Google DeepMind]({OFFICIAL_BLOG})（[Gemini Omni 1.2 Flash]({OFFICIAL_BLOG_1_2})）。",
    ),
}


def freebeat_url(prompt_id=None):
    query = {"prompt_id": prompt_id} if prompt_id else {}
    query.update(utm_source="github", utm_medium="awesome_repo", utm_campaign="gemini_omni_flash")
    return f"{TOOL}?{urlencode(query)}"


def readme_path(language):
    return Path("README.md" if language == "en" else f"README.{language}.md")


def code_block(prompt):
    longest = max((len(run) for run in re.findall(r"`+", prompt)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{prompt}\n{fence}"


def image_link(entry, width, prefix=""):
    url = escape(freebeat_url(entry["id"]), quote=True)
    title = escape(entry["title"], quote=True)
    path = f"{prefix}previews/{entry['id']}.jpg"
    return f'<a href="{url}"><img src="{path}" width="{width}" alt="{title}" title="{title}"></a>'


def hero(grouped):
    music, *other_groups = grouped.values()
    picks = music[:3]
    picks.extend(group[0] for group in other_groups if group)
    picked = {entry["id"] for entry in picks}
    extras = sorted(
        (entry for group in grouped.values() for entry in group if entry["id"] not in picked),
        key=rank,
    )
    return (picks + extras)[:9]


def rank(entry):
    return -entry.get("likes", 0), entry["id"]


def creator_label(entry):
    return f"@{entry['creator']}" if entry["id"].startswith("x-") else entry["creator"]


def render_entry(entry, labels, compact, prefix=""):
    entry_id = entry["id"]
    text = entry["prompt"]
    lines = [
        f'<a id="{entry_id}"></a>',
        f"### {escape(entry['title'])}",
        "",
        image_link(entry, 260, prefix),
        "",
        f"[{creator_label(entry)}]({entry['post_url']}) · **[{labels.try_it} →]({freebeat_url(entry_id)})**",
        "",
        "<details>",
        f"<summary>{labels.prompt}</summary>",
        "",
        code_block("\n".join(text.splitlines()[:3])[:250] + "…" if compact else text),
        "",
    ]
    if compact:
        lines += [f"[{labels.full_prompt}](prompts/{entry['category']}.md#{entry_id})", ""]
    lines += ["</details>", ""]
    return "\n".join(lines)


def render_readme(language, grouped, compact):
    labels = LABELS[language]
    entries = [entry for group in grouped.values() for entry in group]
    names = dict(zip(CATEGORIES, labels.categories, strict=True))
    language_row = " | ".join(
        f"**{other.language}**" if code == language else f"[{other.language}]({readme_path(code)})"
        for code, other in LABELS.items()
    )
    counts = labels.counts.format(prompts=len(entries), creators=len({e["creator"].lower() for e in entries}))
    lines = [language_row, "", "# Awesome Gemini Omni Flash Prompts", ""]
    images = hero(grouped)
    for start in range(0, len(images), 3):
        cells = " ".join(image_link(entry, 240) for entry in images[start:start + 3])
        lines.append(f'<p align="center">{cells}</p>')
    lines += [
        "", f"**{counts}**", "",
        f"**[▶ {labels.make} →]({freebeat_url()})**", "",
        labels.intro, "", f"## {labels.comparison}", "",
        f"|  | {labels.columns[0]} | {labels.columns[1]} |",
        "| --- | --- | --- |",
    ]
    lines.extend(f"| **{aspect}** | {copy} | {click} |" for aspect, copy, click in labels.rows)
    lines += ["", f"## {labels.contents}", ""]
    lines.extend(f"- [{names[key]}](#{key}) ({len(group)})" for key, group in grouped.items() if group)
    lines += [f"- [{labels.skill}](#install-as-a-skill)", f"- [{labels.add}](#add-a-prompt)", ""]
    for key, group in grouped.items():
        if group:
            lines += [f'<a id="{key}"></a>', f"## {names[key]}", ""]
            lines.extend(render_entry(entry, labels, compact) for entry in group)
    lines += [
        '<a id="install-as-a-skill"></a>', f"## {labels.skill}", "",
        f"{labels.skill_text} [SKILL.md](SKILL.md)", "",
        '<a id="add-a-prompt"></a>', f"## {labels.add}", "",
        f"[{labels.issue}]({REPO}/issues/new?template=add-a-prompt.yml) · "
        f"[{labels.pull_request}]({REPO}/compare)", "",
        f"★ **{labels.star}**", "", f"## {labels.credits}", "",
        labels.credit_text, "", "[MIT](LICENSE)", "",
    ]
    return "\n".join(lines)


def render_all(entries):
    grouped = {category: [] for category in CATEGORIES}
    for entry in sorted(entries, key=rank):
        grouped[entry["category"]].append(entry)
    pages = {readme_path(lang): render_readme(lang, grouped, compact=False) for lang in LABELS}
    if all(len(page.encode("utf-8")) < README_LIMIT for page in pages.values()):
        return pages
    pages = {readme_path(lang): render_readme(lang, grouped, compact=True) for lang in LABELS}
    if any(len(page.encode("utf-8")) >= README_LIMIT for page in pages.values()):
        raise ValueError("README exceeds the 512 KB limit even with prompt excerpts")
    for category, title in zip(CATEGORIES, LABELS["en"].categories, strict=True):
        if grouped[category]:
            entries = "\n".join(render_entry(entry, LABELS["en"], False, "../") for entry in grouped[category])
            pages[Path("prompts") / f"{category}.md"] = f"# {title}\n\n[Back to the gallery](../README.md#{category})\n\n{entries}"
    return pages


def main():
    parser = argparse.ArgumentParser(description="Generate the localized Gemini Omni Flash galleries.")
    parser.add_argument("--check", action="store_true", help="Fail if generated Markdown is stale.")
    args = parser.parse_args()
    entries = read_local(ROOT / "data/prompts.json", None)
    if entries is None:
        parser.error("data/prompts.json is missing; run scripts/sync.py first")
    stale = []
    for name, page in render_all(entries).items():
        path = ROOT / name
        expected = page.encode("utf-8")
        if args.check:
            if not path.exists() or path.read_bytes() != expected:
                stale.append(str(name))
        else:
            write_if_changed(path, expected)
    if stale:
        print("Stale files: " + ", ".join(stale))
        return 1
    print("README and category pages are current." if args.check else "Generated README and category pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
