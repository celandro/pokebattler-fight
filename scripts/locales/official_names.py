#!/usr/bin/env python3
"""Fill missing Pokemon, form and move names from Pokemon GO's own texts (fight#557).

  official_names.py TEXTS_DIR      TEXTS_DIR = the Texts folder of a PokeMiners/pogo_assets checkout

A name is matched by its exact English text, so only what the game itself calls it is used. Languages the game
does not have, and names it does not have, are left for locales.py to list.
"""
import collections, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locales as L

GAME = {'de-DE': 'German', 'es-ES': 'Spanish', 'fr-FR': 'French', 'id-ID': 'Indonesian', 'it-IT': 'Italian',
        'ja-JP': 'Japanese', 'ko-KR': 'Korean', 'pt-BR': 'BrazilianPortuguese', 'ru-RU': 'Russian', 'th-TH': 'Thai',
        'tr-TR': 'Turkish', 'zh-TW': 'ChineseTraditional'}


def game_texts(top, language):
    out = {}
    for path in sorted(glob.glob(os.path.join(top, 'Latest *', '**', language + '.txt'), recursive=True)):
        with open(path, encoding='utf-8-sig') as f:
            for key, text in re.findall(r'RESOURCE ID: (.+?)\r?\nTEXT: (.*?)\r?\n', f.read() + '\n'):
                out[key.strip()] = text.strip()
    return out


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
    for lang, language in GAME.items():
        game, texts, left = game_texts(top, language), {}, []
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


if __name__ == '__main__':
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
