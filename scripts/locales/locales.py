#!/usr/bin/env python3
"""Every text must be in every language file (owner's rule, 2026-12-22; fight#557).

  locales.py [--root DIR] check                 fail on missing, broken or untranslated texts
  locales.py [--root DIR] fill                  copy links, page addresses, icon names and bare placeholders from English
  locales.py [--root DIR] missing LANG OUTDIR   write what LANG lacks as OUTDIR/<nn>.json, without the names of
                                                Pokemon and moves, which come from the game's official text
  locales.py verify OUTDIR                      check OUTDIR/out against OUTDIR/in; changes nothing
  locales.py [--root DIR] apply LANG OUTDIR     put OUTDIR/out into LANG's files

A chunk file in OUTDIR/in is {id: [where, English]}; its translation in OUTDIR/out, under the same name, is
{id: text}. A text that is right to leave in English (a brand name, "PvP")
is applied unchanged and recorded in same-as-english.json next to this script, so check accepts it.
"""
import collections, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOKENS = re.compile(r'\{\{[^{}]*\}\}|\$t\([^()]*\)|https?://[^\s<>)"]+|</?[A-Za-z0-9]+[^<>]*>')

ACCENTED = re.compile('[Pp]ok[éÉ](battler|box|plan)')  # Pokebattler, Pokebox and Pokeplan have no accent (owner's rule)


# pokebattler-smecher#504: leagues and cups carry the game's own names. official_names.py writes them here.
LEAGUE_NAMES = os.path.join(HERE, 'league-names.json')
LEAGUE_KEYS = ('combat_great_league', 'combat_ultra_league', 'combat_master_league', 'great_league_remix_title',
               'element_cup_title', 'master_no_legendary', 'ultra_premier_cup_title', 'master_premier_classic_title',
               'ultra_premier_classic_title')
# Our league id -> the game's name, or names put together as we show them
_LEAGUES = {
    'COMBAT_LEAGUE_DEFAULT_GREAT': '{combat_great_league}',
    'COMBAT_LEAGUE_DEFAULT_ULTRA': '{combat_ultra_league}',
    'COMBAT_LEAGUE_DEFAULT_MASTER': '{combat_master_league}',
    'COMBAT_LEAGUE_PREMIER_CUP': '{master_no_legendary}',
    'COMBAT_LEAGUE_ULTRA_PREMIER_CUP': '{ultra_premier_cup_title}',
    'COMBAT_LEAGUE_VS_SEEKER_MASTER_PREMIER_CLASSIC': '{master_premier_classic_title}',
    'COMBAT_LEAGUE_VS_SEEKER_ULTRA_PREMIER_CLASSIC': '{ultra_premier_classic_title}',
    'COMBAT_LEAGUE_VS_SEEKER_GREAT_REMIX': '{great_league_remix_title}',
    'COMBAT_LEAGUE_VS_SEEKER_GREAT_ELEMENT': '{combat_great_league} - {element_cup_title}',
}
LEAGUE_TEXTS = [(name, path + [league, last], template) for name, path, last in
                (('constants.json', ['battlePartyTypes'], 'label'), ('pvp.json', ['navigation', 'leagues'], 'title'))
                for league, template in _LEAGUES.items()]
# Names we used to write that are not the game's: no sentence may bring one back
NOT_THE_GAMES = {
    'es-ES': 'Copa Élite',
    'fr-FR': 'Coupe Premier',
    'id-ID': 'Great League|(?<!Ultra )Premier Cup',
    'pt-BR': 'Great League|Liga (Great|Ultra|Master|Mestre)\\b|Ultraliga',
    'ru-RU': '(Супер|Гипер|Грейт|Ультра|Мастер)[- ]лиг|Суперлиг|Гиперлиг|Мастерлиг|Грейт-',
    'tr-TR': 'Usta Lig\\b|(?<!Ultra )Premier Kupası',
    'zh-TW': '菁英賽|頂級盃',
}


def expected(template, names):
    """The text made of the game's names, or None where the game lacks one of them: ours then stays."""
    try:
        return template.format(**names)
    except KeyError:
        return None


def not_the_games(lang, name, key, text, names):
    for file, path, template in LEAGUE_TEXTS:
        if file == name and json.dumps(path, ensure_ascii=False) == key:
            return expected(template, names) not in (None, text)
    old = NOT_THE_GAMES.get(lang)
    # the game's own names are never old ones ("Мастер-Лига" against "Мастер-лиг" differs by its capital only)
    return old is not None and name in ('constants.json', 'pvp.json') and re.search(old, text) is not None


def read(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8-sig') as f:
        text = f.read()
    return json.loads(text) if text.strip() else {}


def walk(node, path=()):
    for key, value in (node.items() if isinstance(node, dict) else enumerate(node)):
        if isinstance(value, (dict, list)):
            yield from walk(value, path + (key,))
        elif isinstance(value, str):
            yield path + (key,), value


def flat(path):
    return {json.dumps(p, ensure_ascii=False): v for p, v in walk(read(path))}


def files(root):
    top = os.path.join(root, 'en-US')
    return sorted(os.path.relpath(os.path.join(d, f), top) for d, _, fs in os.walk(top) for f in fs if f.endswith('.json'))


def languages(root):
    return sorted(l for l in os.listdir(root) if l != 'en-US' and os.path.isdir(os.path.join(root, l)))


def tokens(text):
    return collections.Counter(re.sub(r'\s+', '', t) for t in TOKENS.findall(text))


def has_words(text):
    return re.search(r'[A-Za-z]{3}', TOKENS.sub('', text)) is not None


def is_code(key, english):
    """A page address or icon name the app uses as it is: translating it breaks a link or an icon."""
    return json.loads(key)[-1] in ('linkTo', 'iconName', 'tabIcon') or re.match(r'(/|itms-apps:)\S*$', english) is not None


ALPHABETS = {'Cyrillic': '\u0400-\u04ff', 'Devanagari': '\u0900-\u0963\u0966-\u097f', 'Bengali': '\u0980-\u09ff',
             'Thai': '\u0e00-\u0e7f', 'Korean': '\uac00-\ud7af', 'Japanese': '\u3041-\u3096\u30a1-\u30fa', 'Chinese': '\u4e00-\u9fff'}
OWN = {'bg-BG': ['Cyrillic'], 'ru-RU': ['Cyrillic'], 'bn-IN': ['Bengali'], 'th-TH': ['Thai'], 'ko-KR': ['Korean', 'Chinese'],
       'ja-JP': ['Japanese', 'Chinese'], 'zh-CN': ['Chinese'], 'zh-TW': ['Chinese']}


def is_broken(lang, text, english):
    """Characters no font can draw, or another language's alphabet that the English text does not have either."""
    if re.search('[\ue000-\uf8ff\ufffd]', text):
        return True
    return any(re.search('[%s]' % letters, text) and not re.search('[%s]' % letters, english)
               for name, letters in ALPHABETS.items() if name not in OWN.get(lang, []))


def problems(root, lang, allowed):
    """(file, key, English text, why) for each text that LANG lacks, breaks or left in English."""
    names = read(LEAGUE_NAMES).get(lang, {})
    for name in files(root):
        ours = flat(os.path.join(root, lang, name))
        for key, english in flat(os.path.join(root, 'en-US', name)).items():
            text = ours.get(key)
            if text is None or (english.strip() and not text.strip()):
                yield name, key, english, 'missing'
            elif is_code(key, english):
                if text != english:
                    yield name, key, english, 'code changed'
            elif tokens(text) != tokens(english) and set(tokens(text)) - set(tokens(english)):
                yield name, key, english, 'placeholders'
            elif is_broken(lang, text, english):
                yield name, key, english, 'broken characters'
            elif ACCENTED.search(text):
                yield name, key, english, 'accent in a product name'
            elif not_the_games(lang, name, key, text, names):
                yield name, key, english, "league name is not the game's"
            elif text == english and has_words(english) and key not in allowed.get(lang, {}).get(name, []):
                yield name, key, english, 'untranslated'


def allowed_file(root):
    """The app keeps its list beside its folder, which holds languages only: src/config/locales-same-as-english.json."""
    beside = root.rstrip('/') + '-same-as-english.json'
    return beside if os.path.exists(beside) else os.path.join(HERE, 'same-as-english.json')


def write(path, data):
    """Saves in the layout the file already has, so a diff shows only the texts that changed."""
    old = ''
    if os.path.exists(path):
        with open(path, encoding='utf-8', newline='') as f:
            old = f.read()
    indent = re.search(r'\n([ \t]+)"', old)
    text = json.dumps(data, ensure_ascii=False, indent=indent.group(1) if indent else 4)
    if not old.strip() or old.endswith('\n'):
        text += '\n'
    if '\r\n' in old:
        text = text.replace('\n', '\r\n')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def is_name(name, key):
    return name == 'constants.json' and json.loads(key)[0] in ('pokemon', 'moves')


def fill(root):
    for lang in languages(root):
        texts = {n + '|' + k: e for n, k, e, why in problems(root, lang, {}) 
                 if why == 'code changed' or why == 'missing' and (is_code(k, e) or not has_words(e))}
        put(root, lang, [('fill', texts)])


def missing(root, lang, out, words=1500):
    texts = [(n, k, e) for n, k, e, _ in problems(root, lang, read(allowed_file(root))) if not (is_name(n, k) or is_code(k, e))]
    chunk, count, part = {}, 0, 1
    for number, (name, key, english) in enumerate(texts, 1):
        chunk[str(number)] = [name + '|' + key, english]
        count += len(english.split())
        if count >= words or number == len(texts):
            write(os.path.join(out, 'in', '%02d.json' % part), chunk)
            chunk, count, part = {}, 0, part + 1
    print('%s: %d texts, %d files' % (lang, len(texts), part - 1))


def verify(out):
    total = bad = same = 0
    for part in sorted(os.listdir(os.path.join(out, 'in'))):
        source, done = read(os.path.join(out, 'in', part)), read(os.path.join(out, 'out', part))
        for i, (where, english) in source.items():
            text = done.get(i)
            total += 1
            same += text == english
            if not isinstance(text, str) or (english.strip() and not text.strip()) or tokens(text) != tokens(english):
                bad += 1
                if bad <= 30:
                    print(part, i, 'not translated' if text is None else 'placeholders, tags or links differ', where)
    print('%d texts, %d wrong or absent, %d left in English' % (total, bad, same))
    return 1 if bad else 0


def apply(root, lang, out):
    parts, absent = [], 0
    for part in sorted(os.listdir(os.path.join(out, 'in'))):
        source, done = read(os.path.join(out, 'in', part)), read(os.path.join(out, 'out', part))
        absent += len(set(source) - set(done))
        parts.append((part, {source[i][0]: text for i, text in done.items() if i in source}))
    put(root, lang, parts)
    print('%s: %d not translated yet' % (lang, absent))


def put(root, lang, parts):
    allowed, bad, done = read(allowed_file(root)), [], 0
    english = {name: flat(os.path.join(root, 'en-US', name)) for name in files(root)}
    changed = {}
    for part, texts in parts:
        for full, text in texts.items():
            name, key = full.split('|', 1)
            source = english.get(name, {}).get(key)
            if source is None or not isinstance(text, str) or (source.strip() and not text.strip()) or tokens(text) != tokens(source) \
                    or is_code(key, source) and text != source:
                bad.append((part, full))
                continue
            tree = changed.setdefault(name, read(os.path.join(root, lang, name)) or {})
            path, node = json.loads(key), tree
            for here, after in zip(path, path[1:]):
                # an old text or list where English now has a group: replaced
                if isinstance(node, dict) and not isinstance(node.get(here, {}), list if isinstance(after, int) else dict):
                    del node[here]
                if isinstance(node, list):
                    while len(node) <= here:
                        node.append([] if isinstance(after, int) else {})
                    node = node[here]
                else:
                    node = node.setdefault(here, [] if isinstance(after, int) else {})
            if isinstance(node, list):
                while len(node) <= path[-1]:
                    node.append('')
            node[path[-1]] = text
            done += 1
            if text == source and has_words(source) and not is_code(key, source):
                keys = allowed.setdefault(lang, {}).setdefault(name, [])
                if key not in keys:
                    keys.append(key)
    for name, tree in changed.items():
        write(os.path.join(root, lang, name), tree)
    write(allowed_file(root), allowed)
    print('%s: applied %d, refused %d' % (lang, done, len(bad)))
    for part, full in bad[:40]:
        print('  refused (placeholders differ, empty or unknown key):', part, full)


def check(root):
    allowed, total = read(allowed_file(root)), 0
    for lang in languages(root):
        found = list(problems(root, lang, allowed))
        total += len(found)
        if found:
            print(lang, dict(collections.Counter(why for *_, why in found)))
            for name, key, _, why in found[:5]:
                print('   %s: %s %s' % (why, name, key))
    print('%d problems' % total)
    return 1 if total else 0


if __name__ == '__main__':
    args = sys.argv[1:]
    root = os.path.normpath(os.path.join(HERE, '..', '..', 'locales'))
    if args[:1] == ['--root']:
        root, args = args[1], args[2:]
    if args[:1] == ['check']:
        sys.exit(check(root))
    elif args[:1] == ['verify'] and len(args) == 2:
        sys.exit(verify(args[1]))
    elif args == ['fill']:
        fill(root)
    elif args[:1] == ['missing'] and len(args) == 3:
        missing(root, args[1], args[2])
    elif args[:1] == ['apply'] and len(args) == 3:
        apply(root, args[1], args[2])
    else:
        sys.exit(__doc__)
