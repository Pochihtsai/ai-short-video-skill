# 常用音效庫的來源與授權

- 51 個音效都是用 Earshot 1.0.0 產生的（https://github.com/Leonxlnx/earshot，MIT 授權，作者 Leonxlnx）。
- Earshot 的授權說明：它產生的聲音歸產生的人所有，可以用在任何用途（含商用），不用標示作者。
- 寫實的聲音（紙張、筆、印章、環境音等）是 Earshot 從公共領域（CC0 或明確放棄著作權）的錄音學來的，例如 BigSoundBank、Kenney 與 Freesound 上的 CC0 上傳；每段錄音的出處列在 Earshot 原始碼的 `earshot/data/*/CREDITS.md`。
- 每個檔案對應的 Earshot 音效 id 寫在 `manifest.json` 的 `earshot_id`；產生方式見 `scripts/make_sfx_library.py`（固定種子 1，重跑會得到相同的聲音）。
- 影片裡不必標示這些音效的來源。
