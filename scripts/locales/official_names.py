#!/usr/bin/env python3
"""Fill missing Pokemon, form and move names from Pokemon GO's own texts (fight#557), and set the league names to
the game's (pokebattler-smecher#504).

  official_names.py TEXTS_DIR      TEXTS_DIR = the Texts folder of a PokeMiners/pogo_assets checkout

A name is matched by its exact English text, so only what the game itself calls it is used. Languages the game
does not have, and names it does not have, are left for locales.py to list.

League and cup names are not only filled but kept equal to the game's: they are written into the language files and
into league-names.json, which `locales.py check` compares against. Sentences naming a league are not rewritten
(they need the language's grammar); the check lists the ones still using a superseded name.
"""
import collections, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locales as L

GAME = {'de-DE': 'German', 'es-ES': 'Spanish', 'fr-FR': 'French', 'id-ID': 'Indonesian', 'it-IT': 'Italian',
        'ja-JP': 'Japanese', 'ko-KR': 'Korean', 'pt-BR': 'BrazilianPortuguese', 'ru-RU': 'Russian', 'th-TH': 'Thai',
        'tr-TR': 'Turkish', 'zh-TW': 'ChineseTraditional'}

# Languages the game does not have: its players see the English names
ENGLISH_NAMES = ('bg-BG', 'bn-IN', 'hu-HU', 'pl')

# The game's Thai font keeps shifted copies of the vowel and tone marks in the private area; only that font draws them
THAI = {0xF700: 0x0E10, 0xF70F: 0x0E0D, 0xF710: 0x0E31, 0xF711: 0x0E4D, 0xF712: 0x0E47}
THAI.update({0xF701 + i: 0x0E34 + i for i in range(4)})
for start in (0xF705, 0xF70A, 0xF713):
    THAI.update({start + i: 0x0E48 + i for i in range(5)})
THAI.update({0xF718 + i: 0x0E38 + i for i in range(3)})


def in_language(top, lang):
    """pogo_assets had its Spanish and Russian files the wrong way round (December 2026): go by the alphabet."""
    language = GAME[lang]
    if language in ('Spanish', 'Russian'):
        cyrillic = re.search('[\u0400-\u04ff]', game_texts(top, 'Spanish').get('pokemon_name_0001', '')) is not None
        if cyrillic:
            language = {'Spanish': 'Russian', 'Russian': 'Spanish'}[language]
    return {k: t.translate(THAI) if lang == 'th-TH' else t for k, t in game_texts(top, language).items()}


def game_texts(top, language):
    out = {}
    for path in sorted(glob.glob(os.path.join(top, 'Latest *', '**', language + '.txt'), recursive=True)):
        with open(path, encoding='utf-8-sig') as f:
            for key, text in re.findall(r'RESOURCE ID: (.+?)\r?\nTEXT: (.*?)\r?\n', f.read() + '\n'):
                out[key.strip()] = text.strip()
    return out


def leagues(root, top):
    names = {}
    for lang in GAME:
        if not os.path.isdir(os.path.join(root, lang)):
            continue
        game = in_language(top, lang)
        names[lang] = {k: game[k] for k in L.LEAGUE_KEYS if game.get(k)}
    L.write(L.LEAGUE_NAMES, names)
    for lang, found in names.items():
        texts = {}
        for name, path, template in L.LEAGUE_TEXTS:
            key = json.dumps(path, ensure_ascii=False)
            if key in L.flat(os.path.join(root, 'en-US', name)) and L.expected(template, found):
                texts[name + '|' + key] = L.expected(template, found)
        L.put(root, lang, [('leagues', texts)])


def main(top):
    root = os.path.normpath(os.path.join(L.HERE, '..', '..', 'locales'))
    english = game_texts(top, 'English')
    wanted = {'pokemon': re.compile(r'(pokemon_name_|form_|filter_key_form)'), 'moves': re.compile(r'move_name_')}
    by_text = {s: collections.defaultdict(list) for s in wanted}
    for key, text in english.items():
        for section, pattern in wanted.items():
            # a form's one-word name ("Normal") means something else for each Pokemon that has it
            if pattern.match(key) and ('_name_' in key or ' ' in text):
                by_text[section][text.lower()].append(key)
    print('English game names:', {s: len(v) for s, v in by_text.items()})
    for lang in GAME:
        game, texts, left = in_language(top, lang), {}, []
        for name, key, text, _ in L.problems(root, lang, {}):
            if not L.is_name(name, key) or not L.has_words(text):
                continue
            section = json.loads(key)[0]
            found = {game[k] for k in by_text[section].get(text.lower(), []) if game.get(k)}
            if len(found) == 1:
                texts[name + '|' + key] = found.pop()
            else:
                left.append(text)
        L.put(root, lang, [('game', texts)])
        print('   left', len(left), left[:6])
    for lang in ENGLISH_NAMES:
        texts = {name + '|' + key: text for name, key, text, _ in L.problems(root, lang, {})
                 if L.is_name(name, key) and by_text[json.loads(key)[0]].get(text.lower())}
        L.put(root, lang, [('game', texts)])
    leagues(root, top)


if __name__ == '__main__':
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
