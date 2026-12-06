"""產生「材質音效」：紙張、筆、印章、玻璃、金屬、木頭、卡片滑動。用程式合成，不必下載，也沒有授權標示問題。
目的：導演原則第 7 條要求聲音配材質，原本的音效庫只有點擊、咻聲、低音重擊這類，缺紙張和寫字聲（2026-12-05 補）。

用法：python3 -I material_sfx.py [輸出資料夾]   預設輸出到本 skill 的 assets/sfx_material/
  需要 numpy 和 ffmpeg。產生好的 mp3 和 manifest.json 已經放在 skill 裡，平常直接用，不必重跑。

合成方法改寫自 Lemo-Opuscar 的 core/audio/sfx.py 與 styles/{blueprint,archive-lighttable,caption-news}/demo/mix.py
（MIT License, Copyright (c) 2026 SecondFirst Pty Ltd, trading as LemoLab；授權全文見 assets/sfx_material/CREDITS.md）。
原版用 scipy 的濾波器，這裡改成只用 numpy 的頻域濾波，讓 Windows 同事的 edge-tts 環境也能跑。"""
import json, os, subprocess, sys, tempfile, wave
import numpy as np

SR = 48000
rng = np.random.default_rng(7)          # 固定種子：每次產生的聲音都一樣


def tt(d): return np.arange(int(round(d * SR))) / SR
def ex(d, tau): return np.exp(-tt(d) / tau)
def nz(d): return rng.standard_normal(int(round(d * SR)))
def norm(x, p=1.0): m = np.abs(x).max(); return x * (p / m) if m > 0 else x
def fit(x, d): n = int(round(d * SR)); return np.pad(x, (0, max(0, n - len(x))))[:n]


def _filt(x, resp):
    """頻域濾波：resp(f) 回傳每個頻率的增益（巴特沃斯幅度曲線）。"""
    n = len(x); f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) * resp(np.maximum(f, 1e-6)), n)
def lp(x, fc, o=2): return _filt(x, lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * o)))
def hp(x, fc, o=2): return _filt(x, lambda f: 1 / np.sqrt(1 + (fc / f) ** (2 * o)))
def bp(x, lo, hi, o=2): return hp(lp(x, hi, o), lo, o)


def thump(v=1.0, f=70):
    d = .35; q = tt(d)
    return norm(np.sin(2 * np.pi * f * q * (1 - .3 * q)) * ex(d, .07) + lp(nz(d), 300) * ex(d, .02) * .5) * v


def clack(pitch=1.0, v=1.0):
    d = .09; q = tt(d)
    x = hp(nz(d), 1200) * ex(d, .004) + sum(a * np.sin(2 * np.pi * f * pitch * q) * ex(d, tau)
        for f, a, tau in [(1200, .6, .02), (2300, .5, .012), (380, .5, .03)])
    return norm(x) * v


def paper_rustle(d=.45):
    """翻動、抽出一張紙：高頻沙沙聲，中間最大聲"""
    return norm(bp(nz(d), 1800, 7000) * np.sin(np.pi * np.linspace(0, 1, int(round(d * SR)))) ** 1.5)


def page_turn():
    """翻頁：紙張揚起的低頻氣流＋一陣沙沙聲"""
    d = .7; q = tt(d)
    puff = lp(nz(d), 250) * np.sin(np.pi * q / d) ** 2 + hp(nz(d), 3000) * ex(d, .05) * .15
    rust = bp(nz(d), 500, 6000) * np.exp(-np.maximum(q - .12, 0) / .12) * (1 + .6 * np.sin(2 * np.pi * 23 * q)) * np.minimum(1, q / .12)
    return norm(norm(puff) * .6 + norm(rust) * .8)


def _pen(d, v=1.0):
    d = max(d, .05); x = bp(nz(d), 1800, 6500)
    grain = np.clip(lp(rng.standard_normal(len(x)), 60) * 6 + 1, .2, 2)      # 紙纖維造成的不規則顆粒
    q = tt(d); e = np.minimum(1, q / .015) * np.minimum(1, (d - q) / .03)
    return norm(x * grain * e) * .5 * v


def pen_write(d=1.2):
    """用筆寫字：一連串短筆畫"""
    out = np.zeros(int(d * SR) + SR // 10); p = 0.0
    while p < d:
        L = rng.uniform(.04, .11); s = _pen(L, rng.uniform(.5, 1)); i = int(p * SR)
        out[i:i + len(s)] += s[:len(out) - i]; p += L + rng.uniform(.02, .07)
    return norm(out)


def marker_squeak(d=.6):
    """白板筆或螢光筆劃過：帶顫動的吱聲"""
    q = tt(d)
    x = bp(nz(d), 1800, 5200) * (.6 + .4 * np.sin(2 * np.pi * 9 * q)) * np.minimum(1, q / .02) * np.minimum(1, (d - q) / .03 + .01)
    return norm(x)


def stamp():
    """蓋章：悶響＋紙面的拍擊"""
    d = .5
    return norm(fit(thump(1, 60), d) + hp(nz(d), 800) * ex(d, .01) * .7 + lp(nz(d), 1500) * ex(d, .04) * .3)


def glass_tap():
    """玻璃輕敲：短敲擊＋高頻餘音"""
    d = .5; x = fit(clack(1.6), d)
    ring = sum(a * np.sin(2 * np.pi * f * tt(d)) * ex(d, tau) for f, a, tau in [(3150, .25, .09), (5230, .15, .05), (1870, .12, .12)])
    return norm(x * .8 + ring * .5)


def metal_tick():
    """金屬小零件卡到位：黃銅的清脆聲"""
    d = .12; q = tt(d)
    x = hp(nz(d), 3000) * ex(d, .0012) + sum(a * np.sin(2 * np.pi * f * q + rng.random() * 6) * ex(d, tau)
        for f, a, tau in [(3100, .6, .014), (5200, .4, .009), (1700, .3, .02)])
    return norm(x)


def wood_knock():
    """木頭敲擊、東西放到木桌上"""
    d = .35
    return norm(fit(clack(.55), d) * .9 + fit(thump(1, 110), d) * .6)


def card_slide(d=.5):
    """卡片或木尺在紙面上滑動"""
    q = tt(d); x = lp(nz(d), 900) * (1 + .3 * np.sin(2 * np.pi * 31 * q)); e = np.sin(np.pi * np.minimum(1, q / d)) ** .7
    return norm(x * e)


SOUNDS = {   # 名稱: (函式, 材質, 用途說明)
    'paper-rustle': (paper_rustle, '紙', '抽出、放下一張紙，文件出現'),
    'page-turn': (page_turn, '紙', '翻頁、換到下一張文件或下一幕'),
    'pen-write': (pen_write, '紙＋筆', '寫字、簽名、清單打勾前的書寫（約 1.3 秒，可以只用前半段）'),
    'marker-squeak': (marker_squeak, '白板筆', '畫重點、劃底線、圈起來'),
    'stamp': (stamp, '印章＋紙', '蓋章、核准、驗收通過'),
    'glass-tap': (glass_tap, '玻璃', '玻璃卡片、螢幕介面輕點、透明面板落定'),
    'metal-tick': (metal_tick, '金屬', '零件卡到位、開關、齒輪咬合'),
    'wood-knock': (wood_knock, '木頭', '東西放到桌上、方塊落地'),
    'card-slide': (card_slide, '紙卡', '卡片滑進來、橫移換場'),
}


def write_wav(path, x):
    x = norm(x - x.mean(), 10 ** (-3 / 20))                  # 峰值 -3 dBFS，和音效庫一樣用 data-volume 調音量
    fade = int(.005 * SR); x[-fade:] *= np.linspace(1, 0, fade)   # 尾端 5 毫秒淡出，避免爆音
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'sfx_material')
    os.makedirs(out, exist_ok=True)
    manifest = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, (fn, mat, use) in SOUNDS.items():
            wav = os.path.join(tmp, name + '.wav'); mp3 = os.path.join(out, name + '.mp3')
            write_wav(wav, fn())
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-ar', '44100', '-b:a', '192k', mp3], check=True)
            dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp3],
                                       capture_output=True, text=True, check=True).stdout)
            manifest[name] = {'file': name + '.mp3', 'duration': round(dur, 2), 'material': mat, 'description': use}
            print(f'{name}\t{dur:.2f}s\t{mat}\t{use}')
    with open(os.path.join(out, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print('寫入', os.path.abspath(out))


if __name__ == '__main__':
    main()
