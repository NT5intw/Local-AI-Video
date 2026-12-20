# Android 交接

最新版本以 [android 分支頂端](https://github.com/NT5intw/Local-AI-Video/commits/android/) 為準。本次接手的基準 commit 為 `10d3f18a99d5d0ecce705643760eced6bdb45273`，對應 0.1-dev 的已編譯 APK。含本文的後續提交可由該分支紀錄追溯。

本輪補上本機 PowerShell 入口與開發、模型、實機紀錄。GitHub 編譯、Pixel 手動安裝與 USB 預檢有既有成功證據。開發環境未找到本機 Android SDK 或 Gradle，受保護的 app-smoke 設定未確認可用。

下一步優先完成核准 APK 部署及 app-smoke，再用官方模型元件建立手機推論基準。已排除把 UI、圖片動畫或模擬影格當成模型驗收，也維持公開儲存庫與私人 Runner 的隔離。需要使用者介入的事項為具管理員權限的首次 APK 部署，或遇到手機實體授權。

## GPT 研究需求

研究回覆請留在 [Issue #1](https://github.com/NT5intw/Local-AI-Video/issues/1)，並標註任務識別碼。三項基準 Commit 均為 `360585f2c2f16df3bf9b4d5a4e915f270c899fcb`。目標候選為官方 `ltxv-2b-0.9.6-distilled.safetensors`，其與現有 VAE 權重相容性待證實。既有 VAE 的 Hugging Face revision 由 CI 寫入各工作產物中的 `vae-revision.txt`，目前尚未獨立讀取該值。

### LTX-R01｜辨識相容權重與影像條件

- 優先級 P0；狀態 待 GPT 研究。
- 具體問題與程式位置：候選 LTX-Video 2B 0.9.6 distilled 能否搭配 `scripts/export_android_vae_encoder.py` 驗證過的 VAE？單圖 latent 如何接入 Transformer，包含尺度、遮罩、張量順序、文字條件及首幀定位。
- 已嘗試：192×192 單幀編碼，ONNX 與 PyTorch 數值比對通過。
- 紀錄：[編碼器日誌](https://github.com/NT5intw/Local-AI-Video/actions/runs/50605135384/job/156148651137)。既有工作成功，完整影像條件尚未執行。
- 研究成果：官方版本與授權、相容的權重 commit、原始碼位置、各張量的 shape／dtype／縮放公式。
- 驗收：可用固定版本及測試輸入，重現官方參考管線首個去噪步驟的輸入張量。

### LTX-R02｜確認最小去噪與取樣規格

- 優先級 P0；狀態 待 GPT 研究。
- 具體問題與程式位置：針對 LTX-Video 2B 0.9.6 distilled，`scripts/export_android_vae_decoder.py` 已驗證的 192×192、9 幀能否用於官方去噪管線？確認取樣步數、時間步、scheduler、CFG/STG 設定及尺寸約束。
- 已嘗試：兩個 latent frames 的 192×192 解碼，輸出 9 幀並通過數值比對。
- 紀錄：[解碼器日誌](https://github.com/NT5intw/Local-AI-Video/actions/runs/50605135384/job/156148650852)。完整去噪尚未執行，沒有該階段錯誤日誌。
- 研究成果：固定 seed 和權重的最小官方 CPU 參考流程，以及 192×192／9 幀若不支援時的最小替代規格。
- 驗收：取得可重現的去噪 latent 與至少一支可解碼且具真實時間變化的參考影片。

### LTX-R03｜確認 Android Transformer 執行與記憶體策略

- 優先級 P1；狀態 待 GPT 研究，可與前兩項並行。
- 具體問題與程式位置：LTX-Video 2B 0.9.6 distilled 的 Transformer 如何在 `android-app/app` 接上 Android ONNX Runtime，含外部權重、注意力算子、CPU 支援及減少峰值 RAM 的載入方式。
- 已嘗試：`.github/workflows/android-onnx.yml` 已完成 VAE 的桌面 CPU 驗證；Android App 已編譯及手動開啟。
- 紀錄：[ONNX CI](https://github.com/NT5intw/Local-AI-Video/actions/runs/50605135384)、[APK CI](https://github.com/NT5intw/Local-AI-Video/actions/runs/50591730039)。目前沒有 Pixel Transformer 實測或失敗日誌。
- 研究成果：有官方版本依據的 Android runtime 與 opset 選擇、已知算子缺口、可量測的 FP16／INT8 或分段載入比較。
- 驗收：提出可重現的最小單步推論驗證，含桌面與 Pixel 數值容差、延遲及峰值 RAM 的量測方式。
