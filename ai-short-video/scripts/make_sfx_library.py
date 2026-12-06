"""產生本 skill 附的音效庫 assets/sfx_library/（50 個短片常用音效＋manifest.json）。
目的：同事不用另外安裝 Earshot，也不用上網找，就有一批音量一致、免標示作者的常用音效（2026-12-06 加，取代先前自己合成的 9 個材質音效）。

平常不必重跑：產生好的 mp3 已經放在 skill 裡。要增減音效時才改下面的 SOUNDS 再跑。
用法（只有維護 skill 的人需要）：<裝了 earshot 的 python> -I make_sfx_library.py
  需要 Earshot（https://github.com/Leonxlnx/earshot，MIT）和 ffmpeg。音效 id 用 `earshot sounds` 查。
授權：Earshot 產生的聲音歸產生的人所有，可商用、不用標示作者；寫實的音效是 Earshot 從公共領域（CC0）錄音學來的。"""
import json, os, re, shutil, subprocess, sys, tempfile

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sfx_library")
EARSHOT = shutil.which("earshot") or os.path.join(os.path.dirname(sys.executable), "earshot")

# (檔名, Earshot 音效 id, 分類, 用途, 指定長度秒數或 None)
# manifest.json 的 peak 是聲音最響的那一刻在第幾秒：要和畫面動作對齊時，data-start 填「動作時間 − peak」
SOUNDS = [
    # 換場
    ("swoosh-in", "swoosh/in", "換場", "咻一聲進來後停住：下一幕、卡片進場", None),
    ("swoosh-out", "swoosh/out", "換場", "咻一聲離開：上一幕退場", None),
    ("whoosh-soft", "whoosh/soft", "換場", "短而輕的咻聲：一般換場", None),
    ("whoosh-fast", "whoosh/fast", "換場", "快而清脆的咻聲：快速切換、元素飛過", None),
    ("whoosh-big", "pro_whoosh_big/swell", "換場", "低沉厚實的咻聲：重要段落開始", None),
    ("slide-panel", "slide/panel", "換場", "面板滑進來輕輕停住：側邊欄、面板、橫移換場", None),
    ("reverse-swell", "reverse_swell/short", "換場", "反向鈸聲漸強：轉折前的吸氣", None),
    # 元素出現
    ("pop-round", "pro_pop_in/round", "元素出現", "圓潤的低音輕彈：圖示、卡片出現", None),
    ("pop-airy", "pro_pop_in/airy", "元素出現", "帶空氣感的輕彈：小元素出現", None),
    ("pop-soft", "ui_pop/soft", "元素出現", "柔和的泡泡聲：清單項目依序出現", None),
    ("thump-appear", "thump/appear", "元素出現", "很短的低音悶響：方塊落定、數字出現", None),
    ("tick-soft", "tick/soft", "元素出現", "極短的乾淨點擊：逐字、逐項出現", None),
    ("click-glass", "pro_click/glass", "元素出現", "清脆的數位點擊：介面操作、游標點下", None),
    ("click-soft", "click/soft", "元素出現", "乾淨明亮的介面點擊：按鈕、勾選", None),
    # 強調
    ("impact-short", "pro_impact/short", "強調", "短的低音撞擊加餘響：重點、數字落定", None),
    ("hit-punch", "cut_hit/punch", "強調", "短促的重低音打擊：剪接點、節拍重音", None),
    ("sub-drop", "pro_sub_drop/soft", "強調", "低音往下沉：揭曉、停頓後的第一聲", None),
    ("riser-short", "riser/snatch", "強調", "短的上升音：揭曉前的鋪陳（約 0.6 秒）", None),
    ("riser-build", "riser/build", "強調", "上升音推向高點：招牌時刻前的鋪陳（約 1.7 秒）", None),
    ("shine-glint", "shine/glint", "強調", "短而亮的閃光聲：關鍵字亮起、圖示發光", None),
    ("sparkle-burst", "sparkle/burst", "強調", "一小陣閃亮聲：完成、獎勵、驚喜", None),
    ("logo-sting", "logo_sting/soft_bloom", "強調", "咻聲接一聲帶亮光的落定：片頭標題、片尾標誌", None),
    # 提示
    ("success-rise", "success/rise", "提示", "三個上升的短音：成功、完成", None),
    ("success-done", "success/done", "提示", "一個清亮的音加高八度：確認、打勾", None),
    ("error-fall", "error/fall", "提示", "兩個往下的低音：錯誤、錯的做法", None),
    ("notify-single", "notify/single", "提示", "一個清亮的鈴音：通知、提醒", None),
    ("countdown-beep", "countdown/beep", "提示", "短的電子嗶聲：倒數每一秒", None),
    ("countdown-go", "countdown/go", "提示", "較長較高的電子音：倒數結束、開始", None),
    ("fanfare", "level_up/fanfare", "提示", "四個上升音停在高音：達成目標、升級", None),
    # 材質
    ("paper-slide", "slide/paper", "材質", "一張紙在桌上滑過：文件出現、抽出一張紙", None),
    ("paper-page", "paper/page", "材質", "翻一頁書：換到下一張文件", None),
    ("page-flick", "next/page", "材質", "快速翻頁加一聲輕響：下一步、下一頁", None),
    ("pencil-write", "pencil/write", "材質", "鉛筆寫字：寫字、簽名、清單打勾前的書寫", 1.5),
    ("marker-write", "marker/whiteboard", "材質", "白板筆書寫，帶吱聲：畫重點、劃底線、圈起來", 1.2),
    ("stamp", "stamp/press", "材質", "蓋章：核准、驗收通過", None),
    ("stapler", "stapler/press", "材質", "釘書機：文件裝訂、定案", None),
    ("pen-click", "pen/click", "材質", "原子筆按一下：開始寫、準備動手", None),
    ("card-deal", "paper/card", "材質", "發一張牌到桌上：卡片落定、選項出現", None),
    ("book-place", "book/place", "材質", "書放到桌上：資料到位、段落結束", None),
    ("glass-tap", "glass/tap", "材質", "指尖輕敲玻璃：玻璃卡片、透明面板", None),
    ("metal-tick", "tick/metal", "材質", "金屬小敲擊：零件卡到位、開關", None),
    ("wood-place", "key/table", "材質", "小東西放到木桌上：物件放下", None),
    ("wood-knock", "knock/table", "材質", "指節敲木桌：提醒注意、敲門", None),
    # 科技
    ("typing-run", "pro_typing_run/soft", "科技", "一串輕快的打字聲：打字效果的標題", None),
    ("key-press", "typing_key/light", "科技", "按一下鍵盤：單一按鍵、輸入", None),
    ("mouse-click", "click/mouse", "科技", "滑鼠按一下：點選畫面上的東西", None),
    ("camera-shutter", "camera/shutter", "科技", "相機快門：截圖、定格、拍照", None),
    ("clock-tick", "clock/tick", "科技", "時鐘滴答一聲：時間、等待", None),
    # 環境音（可循環，鋪在背景）
    ("room-quiet", "room_tone/quiet", "環境音", "安靜的室內空氣聲：讓沒有配樂的段落不會死寂（約 20 秒，可循環）", None),
    ("cafe-busy", "cafe/busy", "環境音", "熱鬧的餐廳人聲和碗盤聲：辦公、生活情境（約 20 秒，可循環）", None),
    ("rain-window", "rain/window", "環境音", "雨打在窗上：安靜、思考的情境（約 12 秒，可循環）", None),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    manifest = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, sid, cat, use, dur in SOUNDS:
            wav, mp3 = os.path.join(tmp, name + ".wav"), os.path.join(OUT, name + ".mp3")
            cmd = [EARSHOT, "make", name, "--sound", sid, "--seed", "1", "-o", wav] + (["--dur", str(dur)] if dur else [])
            line = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.splitlines()[0]
            print(line)
            m = re.search(r"peak at ([\d.]+) s", line)
            lufs = re.search(r"(-?[\d.]+) LUFS", line)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ar", "44100", "-b:a", "160k", mp3], check=True)
            d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                                     capture_output=True, text=True, check=True).stdout)
            manifest[name] = {"file": name + ".mp3", "duration": round(d, 2), "peak": float(m.group(1)) if m else 0.0,
                              "lufs": float(lufs.group(1)) if lufs else None, "category": cat, "description": use, "earshot_id": sid}
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("寫入", os.path.abspath(OUT), len(manifest), "個")


if __name__ == "__main__":
    main()
