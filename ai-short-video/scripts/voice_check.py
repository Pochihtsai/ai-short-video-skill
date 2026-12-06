"""配音回聽檢查：把 voice.mp3 用語音辨識轉回文字，和 script.txt 逐字比對，列出對不上的地方。
目的：配音唸錯、漏字、多唸，或台詞裡的英文、數字唸法怪，在輸出影片前抓出來（做法參考 Lemo-Opuscar 的 asr_check，2026-12-05 加）。

用法（Mac）：<裝了 mlx_whisper 和 opencc 的 python> -I voice_check.py script.txt assets/voice.mp3 [zh|en]
  - 用本機的 mlx_whisper（large-v3-turbo），不上傳；中文辨識結果用 opencc 轉成台灣繁體再比
  - 結束代碼：0 通過，1 有對不上的地方要聽，2 這台電腦沒有語音辨識工具（Windows 目前沒有，改成自己完整聽一次）
判斷：只列對不上的片段，不自動重配。辨識本身也會錯（同音字、數字寫成國字或阿拉伯數字），
  所以每一處都要回去聽那一段：聽起來對就放行，聽起來錯才改台詞或換說法重配。"""
import difflib, re, subprocess, sys, unicodedata

try:
    import mlx_whisper, opencc
except ImportError:
    print('這台電腦沒有 mlx_whisper 或 opencc，略過配音回聽檢查；請自己把配音完整聽一次。')
    sys.exit(2)

if len(sys.argv) < 3:
    sys.exit(__doc__)
script_path, voice_path = sys.argv[1], sys.argv[2]
lang = sys.argv[3] if len(sys.argv) > 3 else 'zh'
script = open(script_path, encoding='utf-8').read()

res = mlx_whisper.transcribe(voice_path, path_or_hf_repo='mlx-community/whisper-large-v3-turbo', language=lang)
heard = res['text']
if lang == 'zh':
    heard = opencc.OpenCC('s2tw').convert(heard)      # 只轉字形，不換詞（s2twp 會把用語也換掉，反而多出差異）

VARIANT = str.maketrans('臺羣着裏', '台群著裡')        # 異體字視為相同


def tokens(s):
    """中文：一個字一個單位；英文與數字：一個詞一個單位。標點、空白都拿掉。"""
    s = unicodedata.normalize('NFKC', s).translate(VARIANT).lower()
    return re.findall(r'[a-z0-9]+(?:[.\'][a-z0-9]+)*|[一-鿿]', s)


a, b = tokens(script), tokens(heard)
sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
sep = '' if lang == 'zh' else ' '
diffs = []
for op, i1, i2, j1, j2 in sm.get_opcodes():
    if op == 'equal':
        continue
    ctx = sep.join(a[max(0, i1 - 6):i1]) + '【' + sep.join(a[i1:i2]) + '】' + sep.join(a[i2:i2 + 6])
    diffs.append((op, sep.join(a[i1:i2]) or '（無）', sep.join(b[j1:j2]) or '（無）', ctx))

ratio = sm.ratio()
print(f'台詞 {len(a)} 個{"字" if lang == "zh" else "詞"}，辨識出 {len(b)} 個，相符比例 {ratio:.1%}')
print('辨識全文：', heard.strip())
if not diffs:
    print('結果：通過，完全相符')
    sys.exit(0)

# 分三級（2026-12-05 用三支舊片測：只差一個字的幾乎都是辨識寫成同音字，例如 杖→障、划→滑、喊→寒）
#   優先聽：漏唸、多唸、連續兩個字以上不同、數字不同、只差一個字但讀音也不同（例如 左→側）
#   抽聽：只差一個字而且讀音相同或相近（多半是辨識寫成同音字）
#   可略過：片尾多出「感謝觀看」這類語音辨識模型常見的幻聽
HALLU = re.compile(r'(感謝|謝謝)(觀看|收看|大家|聆聽)|訂閱|字幕|thanks for watching|thank you', re.I)
NUM = set('〇零一二兩三四五六七八九十百千萬億0123456789')
ALT = {'露': 'lou', '的': 'di', '地': 'di', '得': 'dei', '著': 'zhao', '了': 'liao', '還': 'huan', '長': 'zhang', '重': 'chong', '行': 'hang'}  # 常見破音字的另一個讀音


def sound(py):
    """讀音放寬比對：台灣口音常不分的 ㄣ/ㄥ、ㄓ/ㄗ 等視為相同"""
    py = re.sub(r'^(zh|ch|sh)', lambda m: m.group(1)[0], py)
    return re.sub(r'(an|en|in)g$', r'\1', py)


def pinyin_map(chars):
    """用 macOS 內建的中文轉拼音（不必另外安裝）；失敗就回傳空的，全部當成同音字抽聽"""
    js = ("ObjC.import('Foundation');function run(a){return a[0].split('').map(function(c){"
          "var s=$.NSMutableString.alloc.initWithString(c);$.CFStringTransform(s,null,$.kCFStringTransformMandarinLatin,false);"
          "$.CFStringTransform(s,null,$.kCFStringTransformStripDiacritics,false);return s.js}).join(' ')}")
    try:
        out = subprocess.run(['osascript', '-l', 'JavaScript', '-e', js, chars], capture_output=True, text=True, timeout=30).stdout.split()
        return dict(zip(chars, out)) if len(out) == len(chars) else {}
    except Exception:
        return {}


singles = [(w, g) for op, w, g, _ in diffs if op == 'replace' and len(w) == 1 and len(g) == 1]
PY = pinyin_map(''.join(sorted({c for pair in singles for c in pair}))) if lang == 'zh' and singles else {}


def same_sound(x, y):
    if not PY:
        return True
    rx = {sound(PY.get(x, x))} | ({sound(ALT[x])} if x in ALT else set())
    ry = {sound(PY.get(y, y))} | ({sound(ALT[y])} if y in ALT else set())
    return bool(rx & ry)


kind = {'replace': '唸成別的', 'delete': '沒唸到', 'insert': '多唸了'}
high, low, skip = [], [], []
for d_ in diffs:
    op, want, got, ctx = d_
    if op == 'insert' and HALLU.search(got) and ctx.endswith('【】'):
        skip.append(d_)
    elif op == 'replace' and len(want) == 1 and len(got) == 1 and lang == 'zh' \
            and not ({want, got} & NUM) and same_sound(want, got):
        low.append(d_)
    elif op == 'replace' and lang == 'en' and ' ' not in want and ' ' not in got:
        low.append(d_)
    else:
        high.append(d_)
for title, group in (('優先聽（漏唸、多唸、數字不同、或讀音也不同）', high), ('抽聽（只差一個字、讀音相同或相近，多半是辨識寫成同音字）', low),
                     ('可略過（語音辨識模型在片尾常見的幻聽）', skip)):
    if group:
        print(f'{title}：')
        for op, want, got, ctx in group:
            print(f'  - {kind[op]}：台詞「{want}」→ 聽到「{got}」｜位置：{ctx}')
if high:
    print(f'結果：有 {len(high)} 處要優先聽')
    sys.exit(1)
print('結果：通過（沒有漏唸、多唸；只差一個字的地方抽聽確認即可）')
sys.exit(0)
