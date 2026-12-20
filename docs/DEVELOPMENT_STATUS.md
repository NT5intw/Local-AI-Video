# Android 開發狀態

目前版本 0.1-dev。Android App 已在 Pixel 手動安裝並開啟，GitHub 已編譯 App 和 instrumentation APK。Windows Runner 的 USB 預檢已通過。

本機可用 `tools/pixel-runner/Invoke-PixelDevelopment.ps1` 分別執行 Build、Preflight、AppSmoke。Build 使用本機已安裝的 Gradle；實機模式呼叫受保護的 PixelLab 測試工具。APK 由管理員核准後放入受保護目錄。

目前瓶頸為核准 APK 的本機部署，以及可在 Android 載入的完整推論模型。App 尚無生成入口、影片輸出與播放。
