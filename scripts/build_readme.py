#!/usr/bin/env python3
import argparse
import re
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import urlencode, urlsplit

try:
    from .sync import CATEGORIES, MODEL, ROOT, read_local, write_if_changed
except ImportError:
    from sync import CATEGORIES, MODEL, ROOT, read_local, write_if_changed

PAGE_URL = "https://freebeat.ai/happywan-ai-video-generator"
REPO = "https://github.com/freebeatfit/awesome-muse-video-2-prompts"
SISTER = "https://github.com/freebeatfit/awesome-muse-image-2-prompts"
README_LIMIT = 512_000
FAL_MODELS = "https://fal.ai/models/meta/muse-video-2"
FAL_OPENAPI = "https://fal.ai/api/openapi/queue/openapi.json?endpoint_id=meta/muse-video-2"
PUBLIC_LISTS = {
    "Meta AI Research launch · Dec 16, 2026": "https://research.meta.ai/blog/muse-video2-and-image2",
    "Meta Prompting Guide": "https://dev.meta.ai/docs/skills/muse-video-2-guide.md",
    "Meta Model API Cookbook": "https://dev.meta.ai/docs/cookbook/muse-image-video",
    "fal / Text to Video": f"{FAL_MODELS}/text-to-video",
    "fal / Image to Video": f"{FAL_MODELS}/image-to-video",
    "fal / Reference to Video": f"{FAL_MODELS}/reference-to-video",
    "fal / Video to Video": f"{FAL_MODELS}/video-to-video",
    "fal / Continue Video": f"{FAL_MODELS}/continue-video",
    "fal OpenAPI / Text": f"{FAL_OPENAPI}/text-to-video",
    "fal OpenAPI / Image": f"{FAL_OPENAPI}/image-to-video",
    "fal OpenAPI / Reference": f"{FAL_OPENAPI}/reference-to-video",
    "fal OpenAPI / Video to Video": f"{FAL_OPENAPI}/video-to-video",
    "fal OpenAPI / Continue": f"{FAL_OPENAPI}/continue-video",
    "Higgsfield launch guide": "https://higgsfield.ai/blog/muse-2-0-on-higgsfield",
    "Higgsfield model page": "https://higgsfield.ai/meta-muse/video-2",
    "OpenRouter model page": "https://openrouter.ai/meta/muse-video-2",
}


@dataclass(frozen=True)
class Labels:
    language: str
    counts: str
    make: str
    intro: str
    sister: str
    comparison: str
    columns: tuple
    rows: tuple
    how_title: str
    how_steps: tuple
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
    'en': Labels(
        'English',
        '{prompts} prompts from {creators} creators, updated daily',
        'Make a video now',
        ('**Up to 20 reference images.** **5 audio references.** **4–30 s with native sound.** Meta Muse Video 2 '
         'generates **720p** clips with built-in dialogue, music and sound effects across **16:9, 9:16, 1:1, 4:3, '
         '3:4 and 21:9**—from text, a first frame, multi-reference packs, video edits or clip continuations.'),
        f'> Sister repo · Muse Image 2.0 prompts from the same Meta release → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README vs. one-click on Freebeat',
        ('Copy from README', 'One-click on Freebeat'),
        (('Prompt', 'Copy and paste', 'Open the Freebeat video generator'),
         ('References', 'Tag @Image1, @Video1 and @Audio1 by hand', 'Attach image and audio references in one flow'),
         ('Format', 'Pick 4–30 s and an aspect ratio', 'Set duration and ratio in the generator'),
         ('Music video', 'Plan the track, lyrics and camera beats', 'Start from a music video prompt on Freebeat'),
         ('Try it', 'Switch between docs and tools', 'Open the generator from any example')),
        'How Muse Video 2 prompts work',
        ('**Name references in send order.** Tag images as `@Image1`, `@Image2` … (up to **20**), videos as '
         '`@Video1` … (**1–5**, each ≥4 s, ≤30 s combined), and audio clips as `@Audio1` … (up to **5**, first '
         '**30 s** of each used).',
         '**Sound is always on.** Every clip generates native dialogue, music and sound effects with no sound '
         'switch. Put spoken lines or lyrics in quotes and name the speaker.',
         '**4–30 s at 720p.** Set an integer duration from **4 to 30 s** (default **5**), in **16:9, 9:16, 1:1, '
         '4:3, 3:4** or **21:9**. Prompt cap is **10,000 characters** (**9,964** for image-to-video). No negative '
         'prompt and no seed.',
         '**Text, image and reference modes.** Text-to-video takes a prompt only. Image-to-video takes one '
         'first-frame image plus a prompt (ratio optional, follows the image). Reference-to-video combines up to '
         '**20** `@Image` references and **5** `@Audio` references.',
         '**Video-to-video and continue-video.** Video-to-video edits **1–5** `@Video` clips (restyle, add/remove/'
         'replace subjects, effects, camera or motion; whole-clip changes like weather, time of day or outfits work '
         'best; image and audio references allowed). Continue-video takes one clip ≥4 s (its last **30 s** used), '
         'describes only what happens next, outputs only the new clip, accepts the same references, and uses '
         '`"Hard cut to"` + a new place for a clean break.'),
        'Contents',
        ('Music Videos & Singing',
         'Dance to a Reference Track',
         'Multi-Character Dialogue',
         'Character Consistency',
         'Product & Ads',
         'Restyle & Edit Video',
         'Continue a Clip',
         'Vertical 9:16 Social Clips',
         'More'),
        'Prompt',
        'Read the full prompt',
        'Try it on Freebeat',
        'Install as a skill',
        'Use these prompts in Claude Code or Codex.',
        'Add a prompt',
        'Submit an issue',
        'Open a pull request',
        'Star this repo to find it again.',
        'Credits',
        ('Prompts and previews belong to the creators linked on each entry. Thanks to the official Meta guides, '
         'model pages and public documentation that published these examples.'),
    ),
    'pt': Labels(
        'Português',
        '{prompts} prompts de {creators} criadores, com atualização diária',
        'Crie um vídeo agora',
        ('**Até 20 imagens de referência.** **5 áudios de referência.** **4–30 s com som nativo.** O Meta Muse '
         'Video 2 gera clipes em **720p** com diálogos, música e efeitos sonoros em **16:9, 9:16, 1:1, 4:3, 3:4 '
         'e 21:9**—a partir de texto, primeiro quadro, referências, edição de vídeo ou continuação.'),
        f'> Repositório irmão · prompts do Muse Image 2.0 (mesmo lançamento da Meta) → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README ou um clique no Freebeat',
        ('Copiar do README', 'Um clique no Freebeat'),
        (('Prompt', 'Copie e cole', 'Abra o gerador de vídeo do Freebeat'),
         ('Referências', 'Marque @Image1, @Video1 e @Audio1 à mão', 'Envie imagens e áudios em um só fluxo'),
         ('Formato', 'Escolha 4–30 s e proporção', 'Defina duração e proporção no gerador'),
         ('Videoclipe', 'Planeje faixa, letra e cortes', 'Comece com um prompt musical no Freebeat'),
         ('Testar', 'Alterne entre guias e ferramentas', 'Abra o gerador em qualquer exemplo')),
        'Como funcionam os prompts do Muse Video 2',
        ('**Nomeie referências na ordem de envio.** Use `@Image1`, `@Image2` … (até **20**), `@Video1` … (**1–5**, '
         'cada um ≥4 s, máximo **30 s** somados) e `@Audio1` … (até **5**, usados os primeiros **30 s** de cada).',
         '**Som sempre ligado.** Todo clipe sai com diálogos, música e efeitos nativos, sem botão de mudo. Escreva '
         'falas e letras entre aspas indicando quem fala.',
         '**4–30 s em 720p.** Duração inteira de **4 a 30 s** (padrão **5**), em **16:9, 9:16, 1:1, 4:3, 3:4** ou '
         '**21:9**. Limite de **10.000 caracteres** (**9.964** em imagem para vídeo). Sem prompt negativo e sem seed.',
         '**Texto, imagem e referências.** Texto para vídeo usa apenas o prompt. Imagem para vídeo usa uma imagem '
         'inicial + prompt (proporção opcional, segue a imagem). Referência para vídeo aceita até **20** `@Image` e '
         '**5** `@Audio`.',
         '**Vídeo para vídeo e continuar vídeo.** Vídeo para vídeo edita **1–5** clipes `@Video` (mudanças no clipe '
         'todo como clima, hora do dia e roupas funcionam melhor; aceita `@Image` e `@Audio`). Continuar vídeo usa '
         'um clipe ≥4 s (últimos **30 s**), descreve só o que acontece depois, devolve apenas o novo clipe e usa '
         '`"Hard cut to"` + novo local para corte seco.'),
        'Índice',
        ('Videoclipes e canto',
         'Dança com faixa de referência',
         'Diálogos entre personagens',
         'Consistência de personagem',
         'Produtos e anúncios',
         'Reestilizar e editar vídeo',
         'Continuar um clipe',
         'Clipes verticais 9:16',
         'Mais'),
        'Prompt',
        'Leia o prompt completo',
        'Experimente no Freebeat',
        'Instale como skill',
        'Use estes prompts no Claude Code ou no Codex.',
        'Adicione um prompt',
        'Abra uma issue',
        'Abra um pull request',
        'Dê uma estrela ao repositório para encontrá-lo de novo.',
        'Créditos',
        ('Os prompts e as prévias pertencem aos criadores citados em cada item. Agradecemos aos guias oficiais da '
         'Meta, páginas de modelo e documentação pública.'),
    ),
    'es': Labels(
        'Español',
        '{prompts} prompts de {creators} creadores, con actualizaciones diarias',
        'Crea un vídeo ahora',
        ('**Hasta 20 imágenes de referencia.** **5 audios de referencia.** **4–30 s con sonido nativo.** Meta Muse '
         'Video 2 genera clips en **720p** con diálogos, música y efectos en **16:9, 9:16, 1:1, 4:3, 3:4 y 21:9**—'
         'desde texto, primer fotograma, referencias, edición de vídeo o continuación de clips.'),
        f'> Repositorio hermano · prompts de Muse Image 2.0 (mismo lanzamiento de Meta) → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README o un clic en Freebeat',
        ('Copiar del README', 'Un clic en Freebeat'),
        (('Prompt', 'Copia y pega', 'Abre el generador de vídeo de Freebeat'),
         ('Referencias', 'Etiqueta @Image1, @Video1 y @Audio1 a mano', 'Adjunta imágenes y audios en un solo flujo'),
         ('Formato', 'Elige 4–30 s y relación de aspecto', 'Configura duración y formato en el generador'),
         ('Videoclip', 'Planifica pista, letra y planos', 'Empieza desde un prompt musical en Freebeat'),
         ('Probar', 'Cambia entre guías y herramientas', 'Abre el generador desde cualquier ejemplo')),
        'Cómo funcionan los prompts de Muse Video 2',
        ('**Nombra referencias en orden de envío.** Usa `@Image1`, `@Image2` … (hasta **20**), `@Video1` … (**1–5**, '
         'cada uno ≥4 s, ≤30 s en total) y `@Audio1` … (hasta **5**, se usan los primeros **30 s** de cada uno).',
         '**Sonido siempre activo.** Cada clip incluye diálogos, música y efectos nativos sin interruptor de audio. '
         'Escribe las frases entre comillas indicando quién habla.',
         '**4–30 s en 720p.** Duración entera de **4 a 30 s** (por defecto **5**), en **16:9, 9:16, 1:1, 4:3, 3:4** '
         'o **21:9**. Límite de **10.000 caracteres** (**9.964** en imagen a vídeo). Sin prompt negativo ni seed.',
         '**Modos de texto, imagen y referencias.** Texto a vídeo solo recibe prompt. Imagen a vídeo recibe una '
         'imagen inicial + prompt (formato opcional, sigue a la imagen). Referencia a vídeo combina hasta **20** '
         '`@Image` y **5** `@Audio`.',
         '**Vídeo a vídeo y continuar vídeo.** Vídeo a vídeo edita **1–5** clips `@Video` (cambios globales como '
         'clima, hora del día o vestuario funcionan mejor; admite `@Image` y `@Audio`). Continuar vídeo toma un clip '
         '≥4 s (sus últimos **30 s**), describe solo lo siguiente, devuelve solo el nuevo clip y usa `"Hard cut to"` '
         '+ nuevo lugar para un corte limpio.'),
        'Índice',
        ('Videoclips y canto',
         'Baile con pista de referencia',
         'Diálogos entre personajes',
         'Consistencia de personajes',
         'Productos y anuncios',
         'Reestilizar y editar vídeo',
         'Continuar un clip',
         'Clips verticales 9:16',
         'Más'),
        'Prompt',
        'Lee el prompt completo',
        'Pruébalo en Freebeat',
        'Instala la skill',
        'Usa estos prompts en Claude Code o Codex.',
        'Añade un prompt',
        'Abre una issue',
        'Abre un pull request',
        'Dale una estrella al repositorio para volver a encontrarlo.',
        'Créditos',
        ('Los prompts y las vistas previas pertenecen a los creadores enlazados en cada entrada. Gracias a las '
         'guías oficiales de Meta, páginas de modelos y documentación pública.'),
    ),
    'ja': Labels(
        '日本語',
        '{creators} 人のクリエイターによる {prompts} 件のプロンプトを毎日更新',
        '今すぐ動画を作る',
        ('**参照画像最大 20 枚。参照音声最大 5 本。ネイティブ音声付き 4〜30 秒。** Meta Muse Video 2 は '
         '**720p**・**16:9 / 9:16 / 1:1 / 4:3 / 3:4 / 21:9** で、テキスト・開始フレーム・マルチ参照・動画編集・続き生成に対応します。'),
        f'> 姉妹リポジトリ · 同じ Meta リリースの Muse Image 2.0 プロンプト → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README からコピー / Freebeat でワンクリック',
        ('README からコピー', 'Freebeat でワンクリック'),
        (('プロンプト', 'コピーして貼り付け', 'Freebeat の動画ジェネレーターを開く'),
         ('参照素材', '@Image1 / @Video1 / @Audio1 を手動指定', '画像と音声をまとめて扱う'),
         ('形式', '4〜30 秒と画面比率を選択', 'ジェネレーターで秒数と比率を設定'),
         ('MV', '楽曲・歌詞・カット割りを設計', 'Freebeat の音楽プロンプトから開始'),
         ('試す', '資料とツールを行き来する', '各作例からワンクリックで開く')),
        'Muse Video 2 プロンプトの書き方',
        ('**送信順に参照タグを付ける。** 画像は `@Image1`, `@Image2` …（最大 **20** 枚）、動画は `@Video1` …（**1〜5** 本、各 4 秒以上・合計 30 秒以内）、音声は `@Audio1` …（最大 **5** 本、各先頭 **30 秒**を使用）。',
         '**音声は常にオン。** すべてのクリップに台詞・音楽・効果音が自動生成され、音声オフ設定はありません。台詞や歌詞は引用符で囲み話者を明記します。',
         '**720p で 4〜30 秒。** 秒数は **4〜30** の整数（既定 **5**）、比率は **16:9, 9:16, 1:1, 4:3, 3:4, 21:9**。文字数上限は **10,000 文字**（画像から動画は **9,964** 文字）。ネガティブプロンプトとシードはありません。',
         '**テキスト・画像・参照モード。** テキストから動画はプロンプトのみ。画像から動画は最初の 1 枚 + プロンプト（比率省略時は画像に追従）。参照から動画は最大 **20** 枚の `@Image` と **5** 本の `@Audio` を組み合わせます。',
         '**動画編集と続き生成。** 動画から動画は **1〜5** 本の `@Video` を再スタイル・要素追加/置換・カメラ変更（時間帯・天候・衣装など全体変更が得意、`@Image`/`@Audio` 併用可）。続き生成は 4 秒以上の 1 本（末尾 **30 秒**を使用）から次の展開だけを書き、新しいクリップのみを出力します。場面転換は `"Hard cut to"` + 新しい場所で指定します。'),
        '目次',
        ('ミュージックビデオと歌唱',
         '参照トラックに合わせたダンス',
         '複数キャラクターの会話',
         'キャラクターの一貫性',
         '商品と広告',
         '動画のスタイル変換・編集',
         'クリップの続きを生成',
         '縦型 9:16 SNS クリップ',
         'その他'),
        'プロンプト',
        'プロンプト全文を見る',
        'Freebeat で試す',
        'スキルとしてインストール',
        'Claude Code や Codex でプロンプトを活用できます。',
        'プロンプトを追加',
        'Issue を作成',
        'プルリクエストを作成',
        'また見つけられるように、このリポジトリにスターを付けてください。',
        'クレジット',
        'プロンプトとプレビューは各項目に記載したクリエイターのものです。Meta 公式ガイドと公開ドキュメントに感謝します。',
    ),
    'ko': Labels(
        '한국어',
        '크리에이터 {creators}명의 프롬프트 {prompts}개, 매일 업데이트',
        '지금 영상 만들기',
        ('**참조 이미지 최대 20장.** **참조 오디오 5개.** **네이티브 사운드 포함 4–30초.** Meta Muse Video 2는 '
         '**720p** 해상도와 **16:9, 9:16, 1:1, 4:3, 3:4, 21:9** 비율로 텍스트, 첫 프레임, 멀티 참조, 영상 편집, 이어 생성을 지원합니다.'),
        f'> 자매 저장소 · 같은 Meta 출시의 Muse Image 2.0 프롬프트 → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README에서 복사 또는 Freebeat에서 한 번에 열기',
        ('README에서 복사', 'Freebeat에서 원클릭'),
        (('프롬프트', '복사해서 붙여넣기', 'Freebeat 영상 생성기 열기'),
         ('참조 파일', '@Image1, @Video1, @Audio1 직접 표기', '한 흐름에서 이미지와 오디오 참조 연결'),
         ('형식', '4–30초와 비율 선택', '생성기에서 길이와 비율 설정'),
         ('뮤직비디오', '트랙, 가사, 카메라 큐 설계', 'Freebeat 음악 프롬프트로 시작'),
         ('바로 열기', '문서와 도구를 오가며 작업', '각 예제에서 바로 생성기 열기')),
        'Muse Video 2 프롬프트 작성법',
        ('**전송 순서대로 참조를 지정하세요.** 이미지는 `@Image1`, `@Image2` …(최대 **20장**), 영상은 `@Video1` …(**1–5개**, 각 4초 이상·합계 30초 이하), 오디오는 `@Audio1` …(최대 **5개**, 각 앞 **30초** 사용).',
         '**오디오는 항상 켜져 있습니다.** 모든 클립이 대사·음악·효과음을 함께 생성하며 음소거 스위치는 없습니다. 대사와 가사는 따옴표로 묶고 화자를 적으세요.',
         '**720p, 4–30초.** 길이는 **4–30초** 정수(기본 **5초**), 비율은 **16:9, 9:16, 1:1, 4:3, 3:4, 21:9**. 프롬프트는 최대 **10,000자**(이미지-투-비디오는 **9,964자**)이며 네거티브 프롬프트와 시드는 없습니다.',
         '**텍스트·이미지·참조 모드.** 텍스트-투-비디오는 프롬프트만 입력합니다. 이미지-투-비디오는 첫 프레임 1장 + 프롬프트(비율 생략 시 이미지 기준). 참조-투-비디오는 최대 **20장** `@Image`와 **5개** `@Audio`를 함께 씁니다.',
         '**비디오-투-비디오와 이어 생성.** 비디오-투-비디오는 **1–5개** `@Video`를 리스타일·요소 추가/교체·카메라 변경합니다(시간대·날씨·의상 같은 전체 변경에 강하며 `@Image`/`@Audio` 병행 가능). 이어 생성은 4초 이상 클립 1개(마지막 **30초** 사용) 뒤의 내용만 적고 새 클립만 출력하며, `"Hard cut to"` + 새 장소로 깔끔하게 전환합니다.'),
        '목차',
        ('뮤직비디오와 노래',
         '참조 트랙 기반 댄스',
         '다인 대화 장면',
         '캐릭터 일관성',
         '제품과 광고',
         '영상 리스타일 및 편집',
         '클립 이어서 생성',
         '세로 9:16 소셜 클립',
         '기타'),
        '프롬프트',
        '전체 프롬프트 보기',
        'Freebeat에서 사용해 보기',
        '스킬 설치',
        'Claude Code나 Codex에서 이 프롬프트를 사용하세요.',
        '프롬프트 추가',
        '이슈 등록',
        '풀 리퀘스트 열기',
        '다시 찾을 수 있도록 저장소에 별을 남겨 주세요.',
        '크레딧',
        '프롬프트와 미리보기는 각 항목에 링크된 크리에이터의 것입니다. Meta 공식 가이드와 공개 문서에 감사드립니다.',
    ),
    'de': Labels(
        'Deutsch',
        '{prompts} Prompts von {creators} Kreativen, täglich aktualisiert',
        'Jetzt ein Video erstellen',
        ('**Bis zu 20 Referenzbilder.** **5 Audioreferenzen.** **4–30 s mit nativem Ton.** Meta Muse Video 2 erzeugt '
         '**720p**-Clips mit Dialog, Musik und Effekten in **16:9, 9:16, 1:1, 4:3, 3:4 und 21:9**—aus Text, '
         'Startbild, Multi-Referenzen, Video-Edits oder Fortsetzungen.'),
        f'> Schwester-Repo · Muse Image 2.0 Prompts aus demselben Meta-Release → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README oder ein Klick auf Freebeat',
        ('Aus README kopieren', 'Ein Klick in Freebeat'),
        (('Prompt', 'Kopieren und einfügen', 'Freebeat-Videogenerator öffnen'),
         ('Referenzen', '@Image1, @Video1 und @Audio1 manuell benennen', 'Bilder und Audio in einem Flow nutzen'),
         ('Format', '4–30 s und Seitenverhältnis wählen', 'Dauer und Format im Generator einstellen'),
         ('Musikvideo', 'Track, Text und Kamera planen', 'Mit einem Musikvideo-Prompt in Freebeat starten'),
         ('Testen', 'Zwischen Doku und Tools wechseln', 'Generator direkt aus jedem Beispiel öffnen')),
        'So funktionieren Muse-Video-2-Prompts',
        ('**Referenzen in Sendereihenfolge benennen.** Bilder als `@Image1`, `@Image2` … (bis zu **20**), Videos als '
         '`@Video1` … (**1–5**, je ≥4 s, zusammen ≤30 s) und Audio als `@Audio1` … (bis zu **5**, jeweils die ersten '
         '**30 s**).',
         '**Ton ist immer aktiv.** Jeder Clip enthält Dialog, Musik und Soundeffekte ohne Stummschalter. Dialog und '
         'Gesang in Anführungszeichen mit Sprechernamen schreiben.',
         '**4–30 s in 720p.** Ganzzahlige Dauer **4–30 s** (Standard **5**), in **16:9, 9:16, 1:1, 4:3, 3:4** oder '
         '**21:9**. Prompt-Limit **10.000 Zeichen** (**9.964** bei Bild-zu-Video). Kein negativer Prompt, kein Seed.',
         '**Text-, Bild- und Referenzmodus.** Text-zu-Video braucht nur den Prompt. Bild-zu-Video nimmt ein Startbild '
         '+ Prompt (Format optional, folgt dem Bild). Referenz-zu-Video kombiniert bis zu **20** `@Image`- und **5** '
         '`@Audio`-Referenzen.',
         '**Video-zu-Video und Fortsetzen.** Video-zu-Video bearbeitet **1–5** `@Video`-Clips (Stil, Objekte, Effekte, '
         'Kamera; ganzheitliche Änderungen wie Wetter, Tageszeit oder Outfits gelingen am besten; `@Image`/`@Audio` '
         'möglich). Fortsetzen nutzt einen Clip ≥4 s (letzte **30 s**), beschreibt nur was danach passiert, gibt nur '
         'den neuen Clip aus und nutzt `"Hard cut to"` + neuen Ort für einen harten Schnitt.'),
        'Inhalt',
        ('Musikvideos und Gesang',
         'Tanz zu einem Referenztrack',
         'Mehrpersonen-Dialoge',
         'Charakterkonsistenz',
         'Produkte und Werbung',
         'Video-Restyle & Schnitt',
         'Clip fortsetzen',
         'Vertikale 9:16-Social-Clips',
         'Weitere'),
        'Prompt',
        'Ganzen Prompt lesen',
        'In Freebeat ausprobieren',
        'Als Skill installieren',
        'Nutze diese Prompts in Claude Code oder Codex.',
        'Prompt hinzufügen',
        'Issue erstellen',
        'Pull Request öffnen',
        'Gib dem Repository einen Stern, damit du es wiederfindest.',
        'Danksagung',
        ('Prompts und Vorschaubilder gehören den verlinkten Kreativen. Danke an die offiziellen Meta-Guides und '
         'Dokumentationen.'),
    ),
    'fr': Labels(
        'Français',
        '{prompts} prompts de {creators} créateurs, avec une mise à jour quotidienne',
        'Créez une vidéo maintenant',
        ('**Jusqu’à 20 images de référence.** **5 références audio.** **4–30 s avec son natif.** Meta Muse Video 2 '
         'génère des clips **720p** avec dialogues, musique et effets en **16:9, 9:16, 1:1, 4:3, 3:4 et 21:9**—à '
         'partir de texte, d’une première image, de références, d’éditions vidéo ou de continuations.'),
        f'> Dépôt jumeau · prompts Muse Image 2.0 (même sortie Meta) → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README ou un clic sur Freebeat',
        ('Copiez un prompt', 'Ouvrez-le dans Freebeat'),
        (('Prompt', 'Copier et coller', 'Ouvrir le générateur vidéo Freebeat'),
         ('Références', 'Baliser @Image1, @Video1 et @Audio1 à la main', 'Combiner images et audio dans un seul flux'),
         ('Format', 'Choisir 4–30 s et le ratio', 'Régler la durée et le format dans le générateur'),
         ('Clip musical', 'Planifier le morceau, les paroles et les plans', 'Partir d’un prompt musical sur Freebeat'),
         ('Essayer', 'Alterner entre docs et outils', 'Ouvrir le générateur depuis chaque exemple')),
        'Comment rédiger un prompt Muse Video 2',
        ('**Nommez les références dans l’ordre d’envoi.** `@Image1`, `@Image2` … (jusqu’à **20**), `@Video1` … '
         '(**1–5**, chacune ≥4 s, ≤30 s au total) et `@Audio1` … (jusqu’à **5**, **30 premières secondes** de chaque).',
         '**Le son est toujours actif.** Chaque clip génère dialogues, musique et effets natifs, sans interrupteur '
         'audio. Mettez les répliques entre guillemets avec le nom du personnage.',
         '**4–30 s en 720p.** Durée entière de **4 à 30 s** (défaut **5**), en **16:9, 9:16, 1:1, 4:3, 3:4** ou '
         '**21:9**. Limite de **10 000 caractères** (**9 964** en image vers vidéo). Pas de prompt négatif ni de seed.',
         '**Modes texte, image et références.** Texte vers vidéo prend uniquement le prompt. Image vers vidéo prend '
         'une première image + prompt (ratio optionnel, suit l’image). Référence vers vidéo réunit jusqu’à **20** '
         '`@Image` et **5** `@Audio`.',
         '**Vidéo vers vidéo et continuation.** Vidéo vers vidéo édite **1–5** clips `@Video` (style, ajout/retrait/'
         'remplacement, caméra ; les changements globaux météo, heure ou tenues fonctionnent le mieux ; `@Image` et '
         '`@Audio` autorisés). Continuer prend un clip ≥4 s (ses **30 dernières secondes**), décrit seulement la suite, '
         'renvoie uniquement le nouveau clip et utilise `"Hard cut to"` + un nouveau lieu pour une coupe franche.'),
        'Sommaire',
        ('Clips musicaux et chant',
         'Danse sur piste audio de référence',
         'Dialogues à plusieurs personnages',
         'Cohérence de personnage',
         'Produits et publicités',
         'Restyler et éditer une vidéo',
         'Continuer un clip',
         'Clips sociaux verticaux 9:16',
         'Autres'),
        'Prompt',
        'Lire le prompt complet',
        'Essayer sur Freebeat',
        'Installer comme skill',
        'Utilisez ces prompts dans Claude Code ou Codex.',
        'Ajouter un prompt',
        'Ouvrir une issue',
        'Ouvrir une pull request',
        'Ajoutez une étoile au dépôt pour le retrouver.',
        'Crédits',
        ('Les prompts et aperçus appartiennent aux créateurs cités. Merci aux guides officiels Meta et à la '
         'documentation publique.'),
    ),
    'hi': Labels(
        'हिन्दी',
        '{creators} क्रिएटर्स के {prompts} प्रॉम्प्ट्स, रोज़ाना अपडेट',
        'अभी वीडियो बनाएं',
        ('**20 तक रेफ़रेंस इमेज। 5 ऑडियो रेफ़रेंस। नेटिव साउंड के साथ 4–30 सेकंड।** Meta Muse Video 2 **720p** में '
         '**16:9, 9:16, 1:1, 4:3, 3:4 और 21:9** अनुपात में टेक्स्ट, पहले फ़्रेम, मल्टी-रेफ़रेंस, वीडियो एडिट या क्लिप '
         'आगे बढ़ाने से डायलॉग, संगीत और साउंड इफ़ेक्ट के साथ वीडियो बनाता है।'),
        f'> सिस्टर रिपो · इसी Meta रिलीज़ के Muse Image 2.0 प्रॉम्प्ट्स → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        'README या Freebeat पर एक क्लिक',
        ('README से कॉपी करें', 'Freebeat पर वन-क्लिक'),
        (('प्रॉम्प्ट', 'कॉपी और पेस्ट करें', 'Freebeat वीडियो जनरेटर खोलें'),
         ('रेफ़रेंस', '@Image1, @Video1 और @Audio1 खुद लिखें', 'एक ही फ़्लो में इमेज और ऑडियो जोड़ें'),
         ('फ़ॉर्मैट', '4–30 सेकंड और अनुपात चुनें', 'जनरेटर में अवधि और अनुपात सेट करें'),
         ('म्यूज़िक वीडियो', 'ट्रैक, बोल और शॉट तय करें', 'Freebeat म्यूज़िक प्रॉम्प्ट से शुरू करें'),
         ('आज़माएं', 'डॉक्स और टूल बदलें', 'किसी भी उदाहरण से जनरेटर खोलें')),
        'Muse Video 2 प्रॉम्प्ट कैसे लिखें',
        ('**भेजने के क्रम में रेफ़रेंस नाम दें।** तस्वीरों को `@Image1`, `@Image2` … (**20** तक), वीडियो को `@Video1` … '
         '(**1–5**, हर क्लिप ≥4 सेकंड, कुल ≤30 सेकंड) और ऑडियो को `@Audio1` … (**5** तक, हर क्लिप के शुरुआती **30 सेकंड**)।',
         '**आवाज़ हमेशा चालू रहती है।** हर क्लिप में संवाद, संगीत और ध्वनि प्रभाव साथ बनते हैं—कोई साउंड स्विच नहीं है। '
         'बोलने वाले का नाम लिखें और संवाद या बोल उद्धरण चिह्न में रखें।',
         '**720p पर 4–30 सेकंड।** पूर्णांक अवधि **4 से 30 सेकंड** (डिफ़ॉल्ट **5**), अनुपात **16:9, 9:16, 1:1, 4:3, 3:4** '
         'या **21:9**। प्रॉम्प्ट सीमा **10,000 अक्षर** (इमेज-टू-वीडियो के लिए **9,964**)। कोई नेगेटिव प्रॉम्प्ट या सीड नहीं।',
         '**टेक्स्ट, इमेज और रेफ़रेंस मोड।** टेक्स्ट-टू-वीडियो सिर्फ़ प्रॉम्प्ट लेता है। इमेज-टू-वीडियो एक पहला फ़्रेम + प्रॉम्प्ट '
         'लेता है (अनुपात वैकल्पिक, तस्वीर के अनुसार)। रेफ़रेंस-टू-वीडियो **20** `@Image` और **5** `@Audio` जोड़ता है।',
         '**वीडियो-टू-वीडियो और क्लिप आगे बढ़ाना।** वीडियो-टू-वीडियो **1–5** `@Video` क्लिप बदलता है (मौसम, समय, कपड़े जैसे '
         'पूरे क्लिप के बदलाव सबसे अच्छे चलते हैं; `@Image` व `@Audio` भी चलते हैं)। कंटिन्यू-वीडियो ≥4 सेकंड की एक क्लिप '
         '(आखिरी **30 सेकंड**) से आगे सिर्फ़ अगली घटना लिखता है, केवल नया क्लिप देता है और साफ़ कट के लिए `"Hard cut to"` + '
         'नई जगह इस्तेमाल करता है।'),
        'विषय-सूची',
        ('म्यूज़िक वीडियो और गायन',
         'रेफ़रेंस ट्रैक पर डांस',
         'कई किरदारों के संवाद',
         'किरदार की एकरूपता',
         'उत्पाद और विज्ञापन',
         'वीडियो रीस्टाइल और एडिट',
         'क्लिप आगे बढ़ाएं',
         'वर्टिकल 9:16 सोशल क्लिप्स',
         'और'),
        'प्रॉम्प्ट',
        'पूरा प्रॉम्प्ट पढ़ें',
        'Freebeat पर आज़माएं',
        'स्किल के रूप में इंस्टॉल करें',
        'Claude Code या Codex में इन प्रॉम्प्ट्स का उपयोग करें।',
        'प्रॉम्प्ट जोड़ें',
        'Issue सबमिट करें',
        'Pull Request खोलें',
        'इसे दोबारा आसानी से खोजने के लिए रिपॉजिटरी को Star करें।',
        'श्रेय',
        ('प्रॉम्प्ट्स और प्रीव्यू हर एंट्री से जुड़े क्रिएटर्स के हैं। Meta की आधिकारिक गाइड्स और पब्लिक डॉक्यूमेंटेशन का '
         'धन्यवाद।'),
    ),
    'zh-CN': Labels(
        '简体中文',
        '收录 {creators} 位创作者的 {prompts} 条提示词，每日更新',
        '立即生成视频',
        ('**最多 20 张参考图。最多 5 段参考音频。4–30 秒原生音画同步。** Meta Muse Video 2 输出 **720p** 视频，支持 '
         '**16:9、9:16、1:1、4:3、3:4、21:9**，覆盖文生视频、首帧图生视频、多参考生视频、视频重绘编辑与续拍。'),
        f'> 姐妹仓库 · 同一 Meta 发布的 Muse Image 2.0 提示词 → **[Awesome Muse Image 2 Prompts]({SISTER})**',
        '从 README 复制，或在 Freebeat 一键打开',
        ('复制 README 提示词', '在 Freebeat 一键打开'),
        (('提示词', '复制后粘贴', '打开 Freebeat 视频生成器'),
         ('多参考素材', '手动标注 @Image1、@Video1、@Audio1', '在同一流程里添加图片与音频参考'),
         ('视频规格', '选择 4–30 秒与画面比例', '在生成器里设置时长和比例'),
         ('音乐视频', '构思曲目、歌词与镜头节奏', '从 Freebeat 音乐视频提示词开始'),
         ('试做', '在文档和工具间来回切换', '从任意示例一键打开生成器')),
        'Muse Video 2 提示词怎么写',
        ('**按发送顺序命名参考素材。** 参考图依次写作 `@Image1`、`@Image2` …（最多 **20** 张）；参考视频写作 `@Video1` …'
         '（**1–5** 段，每段 ≥4 秒、总时长 ≤30 秒）；参考音频写作 `@Audio1` …（最多 **5** 段，每段取前 **30 秒**）。',
         '**声音默认常开。** 每条视频都会原生生成对白、音乐和音效，没有关闭声音的开关。对白或歌词放进引号里，并写明说话人。',
         '**720p，4–30 秒。** 时长填 **4 到 30** 的整数秒（默认 **5**），支持 **16:9、9:16、1:1、4:3、3:4、21:9**。'
         '提示词上限 **10,000 字符**（图生视频为 **9,964 字符**）。不支持负向提示词，也不支持 seed。',
         '**文生、图生与多参考模式。** 文生视频只填提示词；图生视频给一张首帧图加提示词（比例可省略，默认跟随首图）；'
         '多参考模式可同时带最多 **20** 张 `@Image` 和 **5** 段 `@Audio`。',
         '**视频编辑与续拍模式。** 视频编辑接收 **1–5** 段 `@Video`，用于换风格、增删替换主体、加特效或改运镜（改天气、时段、'
         '服装等整段变化效果最稳，可叠加图片与音频参考）。续拍接收一段 ≥4 秒视频（取其最后 **30 秒**），提示词只写接下来发生什么，'
         '只输出新片段，可带相同参考，用 `"Hard cut to"` 加新地点可干净切场。'),
        '目录',
        ('音乐视频与演唱',
         '参考音轨舞蹈',
         '多角色对白场景',
         '多图角色一致性',
         '产品与广告',
         '视频重绘与编辑',
         '续拍与场景衔接',
         '竖屏 9:16 社媒短片',
         '更多'),
        '提示词',
        '阅读完整提示词',
        '在 Freebeat 试做',
        '安装为技能',
        '在 Claude Code 或 Codex 中使用这些提示词。',
        '提交提示词',
        '提交 Issue',
        '发起 Pull Request',
        '给仓库点个 Star，下次直接找到。',
        '鸣谢',
        '提示词和预览图归每条所链接的创作者所有。感谢 Meta 官方指南、模型页面与公开文档提供这些示例。',
    ),
}


def freebeat_url(prompt_id=None):
    query = {"prompt_id": prompt_id} if prompt_id else {}
    query.update(utm_source="github", utm_medium="awesome", utm_campaign="muse-video-2")
    return f"{PAGE_URL}?{urlencode(query)}"


def readme_path(language):
    return Path("README.md" if language == "en" else f"README.{language}.md")


def code_block(prompt):
    longest = max((len(run) for run in re.findall(r"`+", prompt)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{prompt}\n{fence}"


def has_preview(entry, root=ROOT):
    return bool(entry.get("has_preview", True)) and (root / "previews" / f"{entry['id']}.jpg").is_file()


def image_link(entry, width, prefix=""):
    url = escape(freebeat_url(entry["id"]), quote=True)
    title = escape(entry["title"], quote=True)
    path = f"{prefix}previews/{entry['id']}.jpg"
    return f'<a href="{url}"><img src="{path}" width="{width}" alt="{title}" title="{title}"></a>'


def hero(grouped):
    music, *other_groups = grouped.values()
    picks = [e for e in music if has_preview(e)][:3]
    for group in other_groups:
        item = next((e for e in group if has_preview(e)), None)
        if item:
            picks.append(item)
    picked = {entry["id"] for entry in picks}
    extras = sorted(
        (entry for group in grouped.values() for entry in group if entry["id"] not in picked and has_preview(entry)),
        key=rank,
    )
    return (picks + extras)[:9]


def rank(entry):
    return -entry.get("likes", 0), entry["id"]


def render_entry(entry, labels, compact, prefix=""):
    entry_id = entry["id"]
    text = entry["prompt"]
    creator = entry["creator"]
    post_url = entry["post_url"]
    if post_url:
        if urlsplit(post_url).hostname in {"x.com", "twitter.com"}:
            creator = f"@{creator}"
        creator = f"[{creator}]({post_url})"
    lines = [
        f'<a id="{entry_id}"></a>',
        f"### {escape(entry['title'])}",
        "",
    ]
    if has_preview(entry):
        lines += [image_link(entry, 260, prefix), ""]
    lines += [
        f"`{MODEL}` · {creator} · **[{labels.try_it} →]({freebeat_url(entry_id)})**",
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
    lines = [language_row, "", "# Awesome Meta Muse Video 2 Prompts", "", labels.sister, ""]
    images = hero(grouped)
    for start in range(0, len(images), 3):
        cells = " ".join(image_link(entry, 240) for entry in images[start:start + 3])
        lines.append(f'<p align="center">{cells}</p>')
    lines += [
        "", f"**{counts}**", "",
        f"**[▶ {labels.make} →]({freebeat_url()})**", "",
        labels.intro, "",
        f"## {labels.comparison}", "",
        f"|  | {labels.columns[0]} | {labels.columns[1]} |",
        "| --- | --- | --- |",
    ]
    lines.extend(f"| **{aspect}** | {copy} | {click} |" for aspect, copy, click in labels.rows)
    lines += ["", '<a id="how-muse-video-2-prompts-work"></a>', f"## {labels.how_title}", ""]
    lines.extend(f"{number}. {step}" for number, step in enumerate(labels.how_steps, 1))
    lines += ["", f"## {labels.contents}", "", f"- [{labels.how_title}](#how-muse-video-2-prompts-work)"]
    lines.extend(f"- [{names[key]}](#{key}) ({len(group)})" for key, group in grouped.items() if group)
    lines += [f"- [{labels.skill}](#install-as-a-skill)", f"- [{labels.add}](#add-a-prompt)", ""]
    for key, group in grouped.items():
        if group:
            lines += [f'<a id="{key}"></a>', f"## {names[key]}", ""]
            lines.extend(render_entry(entry, labels, compact) for entry in group)
    sources = " · ".join(f"[{name}]({url})" for name, url in PUBLIC_LISTS.items())
    lines += [
        '<a id="install-as-a-skill"></a>', f"## {labels.skill}", "",
        f"{labels.skill_text} [SKILL.md](SKILL.md)", "",
        '<a id="add-a-prompt"></a>', f"## {labels.add}", "",
        f"[{labels.issue}]({REPO}/issues/new?template=add-a-prompt.yml) · "
        f"[{labels.pull_request}]({REPO}/compare)", "",
        f"★ **{labels.star}**", "", f"## {labels.credits}", "",
        labels.credit_text + " " + sources, "", "[MIT](LICENSE)", "",
    ]
    return "\n".join(lines)


def render_category_pages(grouped):
    pages = {}
    for category, title in zip(CATEGORIES, LABELS["en"].categories, strict=True):
        if grouped[category]:
            body = "\n".join(render_entry(entry, LABELS["en"], False, "../") for entry in grouped[category])
            pages[Path("prompts") / f"{category}.md"] = f"# {title}\n\n[Back to the gallery](../README.md#{category})\n\n{body}"
    return pages


def render_all(entries):
    grouped = {category: [] for category in CATEGORIES}
    for entry in sorted(entries, key=rank):
        grouped[entry["category"]].append(entry)
    pages = {readme_path(lang): render_readme(lang, grouped, compact=False) for lang in LABELS}
    if any(len(page.encode("utf-8")) >= README_LIMIT for page in pages.values()):
        pages = {readme_path(lang): render_readme(lang, grouped, compact=True) for lang in LABELS}
        if any(len(page.encode("utf-8")) >= README_LIMIT for page in pages.values()):
            raise ValueError("README exceeds the 512 KB limit even with prompt excerpts")
    pages.update(render_category_pages(grouped))
    return pages


def main():
    parser = argparse.ArgumentParser(description="Generate the localized Meta Muse Video 2 galleries.")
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
