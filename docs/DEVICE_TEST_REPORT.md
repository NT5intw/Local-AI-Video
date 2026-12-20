# Pixel 實機測試

| 日期（臺灣） | 測試 | 結果 | 推論耗時／峰值 RAM |
| --- | --- | --- | --- |
| 2026-12-20 | GitHub 觸發 Windows Runner USB 預檢 | 通過。Pixel 11 Pro XL，API 37，電量 93%，電池 25.2°C。 | 此測試未執行推論 |
| 2026-12-20 | 0.1-dev 手動安裝及開啟 | 使用者確認已開啟。 | 此測試未執行推論 |

- [USB 預檢紀錄](https://github.com/NT5intw/Local-AI-Video-Pixel-Lab/actions/runs/50590449736/job/156103042495)
- [APK 編譯紀錄](https://github.com/NT5intw/Local-AI-Video/actions/runs/50591730039)

待驗證項目包含 app-smoke 自動安裝、模型推論、影片解碼播放及斷網運作。
