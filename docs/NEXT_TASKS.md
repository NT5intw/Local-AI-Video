# 下一輪工作

1. 由管理員部署經核准的 APK 與 Android Build Tools 到 PixelLab，從私人 GitHub 儲存庫觸發 app-smoke。
2. 取得真實模型元件，核對授權、版本和 SHA-256，先驗證 VAE 元件的真實輸入及輸出。
3. 串接 Transformer、取樣器及 VAE，從模型原生支援的最小規格開始。
4. 加入只存在於 Debug 測試的生成入口，量測耗時、峰值 RAM、電池溫度並擷取限本 App 的日誌。
5. 驗證生成影片可解碼、播放、影格有時間變化，完成離線實測。
