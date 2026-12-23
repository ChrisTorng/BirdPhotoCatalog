# 鳥照圖庫 BirdPhotoCatalog

本機優先的繁體中文鳥類照片圖庫。遠端 Windows 持有照片、SQLite 與網站；有 GPU 的筆電領取辨識工作，兩台使用同一套網站及人工校正結果。家人只看到你明確分享的照片。無付費 API，原始檔案不寫入、不移動、不刪除。

## 遠端 Windows（圖庫伺服器）

Python 3.12，PowerShell：

```powershell
git clone https://github.com/ChrisTorng/BirdPhotoCatalog.git
cd BirdPhotoCatalog
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py --data D:\BirdPhotoCatalogData
```

開啟 http://127.0.0.1:8765 ，以伺服器終端機顯示的管理員金鑰登入。由「管理」加入一或多個鳥照資料夾，遞回掃描。SQLite 及衍生縮圖在指定的 data 資料夾；不放 OneDrive 同步中的活躍 SQLite，不將個人資料/金鑰/照片提交 Git。建議停止伺服器後定時備份整個 data 目錄（或採用 SQLite backup API）。縮圖只是可重建快取。

兩台與家人使用同一台伺服器時，改用 `server.py --data D:\BirdPhotoCatalogData --host 0.0.0.0 --allow-host 遠端電腦名稱 --allow-host 192.168.1.100`（換成實際名稱/IP），Windows Firewall 僅允許私人網路指定家用子網的 TCP 8765，從其他電腦用 `http://遠端電腦名稱:8765` 存取。不要做網際網路 port forwarding；HTTP 不加密管理金鑰或照片，跨不可信網路請用 HTTPS（`--ssl-certfile`、`--ssl-keyfile` 或反向代理）或既有 Tailscale。家人不需管理員金鑰，未分享照片及原始路徑不公開。

SMB 不必要：伺服器直接讀 Windows 磁碟，筆電由 API 取得待辨識原始檔。若有其他電腦的照片，伺服器也可加入已驗證可讀的 UNC 路徑（SMB2/3、特定使用者唯讀、Private profile）。

## 筆電 GPU 工作程式

同一份 repo，不需要複製 SQLite 或照片。安裝 Python 3.12，建立獨立環境及 CUDA 版 PyTorch/torchvision（依 [PyTorch 官方選擇器](https://pytorch.org/get-started/locally/) 所示 Windows/Pip/CUDA 版本，並確認 CUDA/cuDNN 與 [ONNX Runtime](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html) 相容）。

```powershell
py -3.12 -m venv .venv-gpu
# 以 .\.venv-gpu\Scripts\python.exe -m pip 執行官方 PyTorch CUDA 安裝命令
.\.venv-gpu\Scripts\python.exe -m pip install -r requirements-worker.txt
.\.venv-gpu\Scripts\python.exe worker.py --download-models
.\.venv-gpu\Scripts\python.exe worker.py --server http://遠端電腦名稱:8765 --device cuda
```

輸入「GPU 工作程式金鑰」（非管理員金鑰）。使用管理介面的「辨識本頁」或「辨識所有未處理」排入工作。工作程式由伺服器下載原始檔解碼並在本機辨識，回傳鳥框及候選，核對 SHA-256；可中斷後由待處理佇列重新接續。預設要求 CUDA，初始化失敗會報錯而不偷偷改用 CPU。`--device cpu` 僅測試用途，需安裝 CPU PyTorch/torchvision 及 `onnxruntime`（不要與 GPU 套件混裝）。

## eBird

- [Download My Data](https://ebird.org/downloadMyData) 取得個人 CSV 或 ZIP；相同 Submission ID 可重複匯入而不新增重複紀錄。官方 eBird API key 不是個人鳥單 OAuth，公開 API 不提供個人完整歷史。
- [官方中文分類名錄](https://api.ebird.org/v2/ref/taxonomy/ebird?fmt=csv&locale=zh) 匯入後顯示中文、科、屬。內建 [eBirdScripts 簡稱](https://github.com/ChrisTorng/eBirdScripts/blob/main/counter/aliases.mjs)，沒有簡稱時顯示全名；未配對分類保留學名及原始名稱，不猜測。
- EXIF 拍攝時間優先，無 EXIF 才用資料夾日期；多鳥單以地點和拍攝時段配對，含糊保留人工選擇。地點簡稱及資料夾已知鳥種可設定；資料夾鳥種優先於配對鳥單。只用可靠配對的鳥單作候選，鳥單的隻數不是照片中的隻數。
- 全球候選保留；鳥單外高分提示、相似度低或遠距小鳥保留「未辨識」，不改 eBird。
- 首版尚未整合 eBirdDashboard 的自動增量入口與地點／月份出現頻率；GPS 已保留於鳥單，未把近期熱點誤當歷史分布。等待使用者的實際資料夾命名格式再調整自動解析。

## 功能

資料夾樹、分頁及延遲縮圖載入、EXIF 日期排序、鳥種任一/全部交集、科、屬、最低鳥框數及未辨識篩選、手動增加/移除鳥框、修正鳥名、個別分享、工作佇列。完全相同照片以 SHA-256 辨識；移動或改名後保留既有辨識及校正。重新壓縮/編輯過的圖片不視為同一原始檔。辨識模型更新不覆蓋人工確認。首版支援 JPEG/PNG/WebP/TIFF/BMP，RAW/HEIC 尚未支援。

## 辨識模型與授權

- [WingCLIP-0.3](https://huggingface.co/johnlian/WingCLIP-0.3) 固定修訂版，**CC BY-NC 4.0（非商業使用）**；原始模型/權重不包含於 repo。以官方 FP32 ONNX 匯出和文字向量做本機鳥種排序。模型公開評測偏北美，不能當臺灣準確率。
- [torchvision Faster R-CNN ResNet50 FPN v2](https://pytorch.org/vision/stable/models/generated/torchvision.models.detection.fasterrcnn_resnet50_fpn_v2.html) COCO 物件偵測，將每隻鳥分框；大圖分區重疊掃描並去除重複框。遠處鳥可能漏偵測，框數是估計，非保證。分數是模型相似度/偵測值，不能當已校準的辨識機率。
- 本 repo 原創程式 MIT；外部程式、模型、分類資料、照片分別遵循原授權。取得模型及分類名錄均由使用者本機進行。沒有 CI artifact 或部署服務。

```sh
python -m unittest discover -s tests -v
```
