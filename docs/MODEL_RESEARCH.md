# Android 圖生影模型研究

| 候選 | 發布與授權 | 規模及執行證據 | 決策 |
| --- | --- | --- | --- |
| MobileI2V | 模型卡標記 MIT | 作者報告 0.27B 並展示行動端結果；本專案尚未在 Pixel 重現。完整模型包大小與峰值 RAM 待量測。 | 優先驗證現有 ONNX VAE 輸出，對齊官方 Transformer、取樣器及張量規格。 |
| LTX-Video 2B 0.9.6 distilled | 公開模型卡連到該版本專屬授權，分發前需核對 | 2B 級，權重檔大小與 Android 峰值 RAM 待驗；尚無本專案的 Pixel 實測。 | 備選，先驗證量化及 Android 執行相容性。 |
| CogVideoX-5B-I2V | 公開權重，模型卡標記自訂授權 | 5B 級，完整包與 Android 峰值 RAM 待驗。 | 暫緩，模型規模較大且授權需要逐項核對。 |

- [MobileI2V 官方程式碼](https://github.com/hustvl/MobileI2V)
- [MobileI2V 官方模型卡](https://huggingface.co/hustvl/MobileI2V)
- [LTX-Video 官方模型卡](https://huggingface.co/Lightricks/LTX-Video)
- [CogVideoX 官方模型卡](https://huggingface.co/zai-org/CogVideoX-5b-I2V)

第一階段先建立 CPU 基準，比對單一算子輸出，再串接編碼、去噪與解碼。GPU 或 NPU 能力以執行框架實測確認。

原有 Android ONNX 轉換腳本對應 **LTX-Video VAE**。這條 192×192 驗證線是 LTX 的元件測試，須使用與該 VAE 配套的去噪模型及取樣器。MobileI2V 的模型規格需獨立驗證。GitHub 僅保存驗證報告與權重版本識別，模型檔留在當次編譯環境。
