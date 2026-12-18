# Windows + Pixel USB 實機測試（Android 分支）

## 現況及設計

原始碼 NT5intw/Local-AI-Video 是公開儲存庫，維持 android 分支開發、main 分支 iOS 成果不動。公開庫不註冊自架 Runner。另設一個免費、私人、僅本人有權限的控制庫（建議 NT5intw/Local-AI-Video-Pixel-Lab），手動觸發固定本機腳本，既不 checkout 公開程式碼，也不下載 APK、不讀取 Actions secrets、不使用第三方 Actions、不接受任意命令或路徑。GitHub 自架執行器目前不收 Actions 計算費，無需付費服務或訂閱；仍有現有電腦及電費成本。不要啟用付費雲端 Runner 或上傳 Actions artifacts。

實機腳本有兩個模式：
- preflight：驗證明確指定且唯一的實體 USB 裝置、授權狀態、Google Pixel 型號、Android API、電池資訊。JSON 不包含裝置序號、原始 ADB 輸出。
- app-smoke：使用本機人工審核、固定 SHA256 及套件名稱的 app APK 和 instrumentation APK；安裝後執行測試，測試失敗或零測試時回傳非零。現有 android 分支尚無可編譯 App，因此此入口尚無實際 APK 可執行。測試通過不代表生成模型已可離線運作。

## 1. Windows 一次性準備

1. 優先選專用測試電腦或可隔離 USB 的專用虛擬機；若使用日常電腦，須理解 Runner 能以該帳號權限執行任意程式，無法提供 VM 級隔離。建一個本機**標準使用者** PixelLabRunner（不要加入 Administrators、不要登入私人資料或瀏覽器、GitHub CLI 及雲端憑證）。不要在公司電腦配置。
2. 管理者用官方來源安裝 Python 3.10 以上（目標 C:\PixelLab\Python，或依實際路徑修改私人工作流程）、下載 Android SDK Platform-Tools，解壓到 C:\PixelLab\platform-tools。若 Windows 未識別 Pixel，使用官方 Google USB Driver。App 模式另需官方 SDK Build-Tools 的 aapt.exe 及其完整同版資料夾。來源：https://www.python.org/downloads/windows/ 、https://developer.android.com/tools/releases/platform-tools 、https://developer.android.com/studio/run/win-usb 。
3. 由管理者審閱並複製本分支 tools/pixel-runner/pixel_test.py、test_pixel_test.py、config.example.json 到 C:\PixelLab；將 config.example.json 複製為 config.json。用 Windows 資料夾安全性設定保護 Python、ADB、腳本及設定：SYSTEM/Administrators 完全控制；PixelLabRunner 僅讀取和執行，不具修改權，移除其他不必要的授權並檢查繼承權限。Runner 自身可寫目錄另外使用 C:\PixelRunner，不放進受保護的程式資料夾。若設定 ACL 後 Python 或 ADB 無法啟動，先以該標準帳號確認；ADB 金鑰應寫入自己的使用者設定檔，勿放進程式目錄。
4. 以 PixelLabRunner 登入 Windows，用 USB 資料傳輸線接 Pixel；手機開啟開發人員選項、USB 偵錯，無線偵錯保持關閉。首次連線在手機確認這台電腦的 RSA 授權。使用無敏感資料的測試手機或專用使用者設定檔；USB 偵錯有資料外洩風險。不要使用 adb tcpip、adb connect 或開放 5037/5555 連接埠。

在該標準帳號 PowerShell 執行：

```powershell
& 'C:\PixelLab\platform-tools\adb.exe' devices -l
& 'C:\PixelLab\platform-tools\adb.exe' -d get-serialno
& 'C:\PixelLab\platform-tools\adb.exe' -d shell getprop ro.product.model
```

只有一台 USB 裝置，狀態必須為 device。管理者將實際序號及完整型號填入本機 config.json，路徑保持絕對路徑。勿將 config.json 或 APK 送到 GitHub。先以標準使用者本機測試：

```powershell
Set-Location C:\PixelLab
& 'C:\PixelLab\Python\python.exe' -B -m unittest -v test_pixel_test
& 'C:\PixelLab\Python\python.exe' -I -B 'C:\PixelLab\pixel_test.py' --config 'C:\PixelLab\config.json' --mode preflight
$LASTEXITCODE
```

預期 JSON status 為 passed、usb 為 true，退出碼 0。失敗退出碼非 0，請檢查 USB 線、授權、序號與型號。如兩台 USB 裝置同時連接，必須拔掉非測試裝置。

## 2. 建立隔離的私人 Runner

1. 在 GitHub 建立全新 **Private** 私人控制庫（只限自己，不邀請 collaborator、不開放 fork 或 PR 工作流程）。原公開庫保持原狀，不在該庫或組織層級註冊 runner。
2. 將本分支 private-controller-workflow.yml 內容審閱後存到私人控制庫 main 分支的 .github/workflows/pixel-lab.yml。此模板位於公開 repo 的普通工具資料夾，並非公開庫的可執行 workflow。
3. 私人庫 Settings → Actions → General：Workflow permissions 設唯讀；不允許 Actions 建立或核准 PR；如可用，限制第三方 Actions（此模板不需要任何 Actions）。只允許本人修改控制庫及工作流程；可用的分支保護應開啟。重要：workflow 的 if、標籤與 permissions 只能限制本模板，不能阻止有寫權的人新增惡意 workflow；私人、獨占控制庫是主要邊界。
4. Settings → Actions → Runners → New self-hosted runner → Windows → x64。以標準帳號在 C:\PixelRunner 下載、解壓，驗證 GitHub 頁面提供的下載雜湊並執行其當下顯示的 config.cmd 指令。註冊 scope 必須是私人控制庫。使用自訂標籤 pixel-local-ai-video，保留預設 self-hosted / Windows / X64 標籤。註冊 token 為短期憑證，僅在本機使用，勿貼入聊天或提交。
5. 設定時選擇非服務模式（避免 LocalSystem 或高權限服務）。在標準帳號終端執行 C:\PixelRunner\run.cmd，僅在準備測試時啟動。確認 GitHub 顯示 Idle。手機必須保持可用 USB 連線。

官方註冊文件：https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners
安全參考：https://docs.github.com/en/actions/reference/security/secure-use
計費：https://docs.github.com/en/actions/concepts/billing-and-usage

## 3. 觸發與驗證

私人控制庫 Actions → Pixel USB tests → Run workflow → Branch: main → mode: preflight → Run workflow。成功時只顯示精簡 JSON，沒有上傳 APK / 影片 / 相片。若 runner offline 或 job queued，檢查 run.cmd 是否執行、標籤是否吻合。不需要設定排程或開放對外連接埠。

未來 Android 實作完成並產出 App + AndroidJUnitRunner test APK 後，由本人審閱來源與 APK，確認簽章/來源可信任，再將兩者置於 C:\PixelLab\approved；以 Get-FileHash -Algorithm SHA256 計算並比對人工核准的雜湊。複製 config.app.example.json 為 C:\PixelLab\config.app.json，修改實際套件、型號、序號、工具路徑和雜湊，套用同樣唯讀 ACL。不要讓公開 CI 改寫該目錄或自動核准雜湊。根目錄與設定檔皆應由管理者控制。先手動執行：

```powershell
& 'C:\PixelLab\Python\python.exe' -I -B 'C:\PixelLab\pixel_test.py' --config 'C:\PixelLab\config.app.json' --mode app-smoke
```

此操作會安裝/更新兩個核准的套件，可能覆蓋同簽章現有 App；測試專用裝置及套件才可使用。測試 APK 必須包含 AndroidJUnitRunner、具備有效的 instrumentation 測試；腳本傳入 pixelLabRunId 供日後測試程式實作獨立輸出。確認 local smoke 成功後，才在私人庫手動選 app-smoke。未設定 app config 時直接失敗，不會安裝任何套件。

## 4. 真正圖生影驗收（尚未實作）

需由 Android 測試 App 加入測試：飛航模式或其他可驗證的網路隔離、已核准本地模型配置、使用非敏感測試圖、實際推論、輸出可解碼 MP4（至少兩有效影格、有可量測的動態變化，而非僅靜態縮放動畫）、記錄耗時及最高記憶體使用。實際 Pixel 測試通過後才標記離線圖生影可用。現階段腳本只驗證設備與 instrumentation 入口，generation_verified 永遠為 false，避免誤報。

## 5. 關閉、撤回、更新

測試完畢停止 run.cmd（Ctrl+C），拔掉手機、關閉 USB 偵錯或撤銷 USB 偵錯授權。若不再使用，於私人庫 Settings → Actions → Runners 移除 runner，依 GitHub 提供的指令撤銷註冊。若懷疑遭入侵，隔離電腦、撤銷憑證、重建 runner 帳號與環境。更新工具與腳本時，由本人審閱指定 android commit，人工置換受保護檔案；禁止在 Runner job 內自動下載公開分支最新版本。
