# Android 交接

最新版本以 [android 分支頂端](https://github.com/NT5intw/Local-AI-Video/commits/android/) 為準。本次接手的基準 commit 為 `10d3f18a99d5d0ecce705643760eced6bdb45273`，對應 0.1-dev 的已編譯 APK。含本文的後續提交可由該分支紀錄追溯。

本輪補上本機 PowerShell 入口與開發、模型、實機紀錄。GitHub 編譯、Pixel 手動安裝與 USB 預檢有既有成功證據。開發環境未找到本機 Android SDK 或 Gradle，受保護的 app-smoke 設定未確認可用。

下一步優先完成核准 APK 部署及 app-smoke，再用官方模型元件建立手機推論基準。已排除把 UI、圖片動畫或模擬影格當成模型驗收，也維持公開儲存庫與私人 Runner 的隔離。需要使用者介入的事項為具管理員權限的首次 APK 部署，或遇到手機實體授權。
