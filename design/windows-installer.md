# Windows installer 規劃 (2026-12-09)

## 現況 (讀過程式後)

- `build_exec.bat [--bundle-mlt]` 用 PyInstaller (`packaging/kiasecut.spec`) 做出 `app-build-exec\kiasecut\`：
  `kiasecut.exe` + `engine\` (渲染引擎) ，onedir，沒有安裝程式。
- `--bundle-mlt` 把**本機已裝的 Kdenlive** 的 `bin`、`lib\mlt`、`share\mlt` 複製到 `kiasecut\mlt\` (幾百 MB) ，
  其中 `bin` 帶著 Kdenlive 的 `ffmpeg.exe`。
- 啟動時 `packaging/entry.py:36` 發現 `<exe>\mlt` 就把 `KIASECUT_MLT` 指過去；
  `kiasecut/mltlib.py` 和 `kiasecut/build.py` (`find_ffmpeg`) 都靠這個變數找 MLT 和 ffmpeg。
  所以 **bundle 後的資料夾不需要改程式就能獨立跑**，installer 只要把資料夾包好。
- `THIRD-PARTY-NOTICES.md` 已寫「--bundle-mlt 版帶著 Kdenlive 的 MLT/Qt/FFmpeg，授權檔要跟著」。

## 建議做法

用 **Inno Setup** (免費，一個 `.iss`) 包 `app-build-exec\kiasecut\` (已 `--bundle-mlt`) 成 `KiaseCut-Setup-<版本>.exe`。

安裝程式做的事：
1. 裝到 `%LOCALAPPDATA%\Programs\KiaseCut` (不要 admin 權限，使用者也能自己更新) ；可選 Program Files。
2. 開始選單 + 桌面捷徑，圖示用 `.cache\app-icon.ico` (build_exec.bat 已產生) 。
4. 解除安裝：只刪安裝資料夾，**不碰**使用者的專案與 Library。
5. 附 `LICENSE`、`THIRD-PARTY-NOTICES.md`、`LICENSES\`，安裝時顯示 GPL。

## 要先做/決定的事

1. **來源 Kdenlive 版本固定**：bundle 抓的是這台電腦裝的那份。建一台乾淨環境或把版本寫進 CHANGELOG，
   不然每次 build 的 ffmpeg/MLT 不一樣。
2. **ffmpeg 授權**：Kdenlive 的 ffmpeg 通常是 GPL build (含 x264) → 整包 GPL (KiaseCut 本身已是 GPL-3，沒衝突) ，
   但要在 notices 把「Used, not carried」那段改成「Carried」，並附 Kdenlive 的 `share\` 授權檔與原始碼取得方式。
3. **大小**：預期 500 MB~1 GB。Inno Setup 用 LZMA2 solid 壓縮大概能小 30–40%；
   超過 2 GB 要用 `DiskSpanning`，目前不會碰到。
4. **更新機制**：現在 Windows 靠 `update.bat` (git pull) ，installer 版沒有 git。
   先做法：發新版 = 發新 installer，覆蓋安裝；之後再考慮程式內「檢查更新」。
5. **簽章**：沒有 code signing 憑證，SmartScreen 會跳「未知發行者」。
   朋友用的話告訴他按「其他資訊 → 仍要執行」；要消掉就得買憑證 (或 SignPath 對開源專案免費申請) 。
6. **只有 zip 還是也要 installer**：現有 Windows zip 流程 (見 0.4.0b1 release) 可保留，installer 當另一個 asset。

## 步驟

1. `packaging/windows/kiasecut.iss`：寫 Inno Setup 腳本 (版本從 `pyproject.toml` 讀) 。
2. `build_installer.bat`：呼叫 `build_exec.bat --bundle-mlt` (需要免互動：現在結尾有 `pause`，要加 `--no-pause`) → `iscc kiasecut.iss`。
3. 在乾淨 Windows (或朋友電腦) 試：裝 → 開專案 → 匯出 (驗證 ffmpeg) → 解除安裝。
4. 改 `THIRD-PARTY-NOTICES.md`、README 的 Windows 段、CHANGELOG。
5. `start_kiasecut.bat` 不動：它仍是「從原始碼跑」的入口。

## 未決

- 要不要同時做 winget / scoop 上架 (需要穩定的下載網址，先放 GitHub release) 。
- installer 版是否也要附 GPU 選擇/NVIDIA 相關的首次啟動設定 (見 `design/gpu-selection.md`) 。
