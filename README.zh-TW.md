# hermes-memory-kit

[English](README.md)

給 [Hermes Agent](https://hermes-agent.nousresearch.com/) 用的長期記憶系統。它讓記憶保持精簡、保持最新，每一條都指得出出處。儲存和搜尋都在本機：不用另外的 API 金鑰、不用記憶服務，也不綁特定廠商。唯一需要的模型，是你在 Hermes 裡已經設定好的模型。

**適合誰：** 每天用同一個 Hermes 代理人、一用就是好幾個月，希望它把專案、決定和偏好記對的人。它需要一點維護：代理人會寫 wiki，你每天早上看一份簡短報告。如果你想要裝完就不用管的記憶，這套不適合。

它主要是一套規則，再加上大約 1,000 行腳本，讓規則能真的照著跑：

1. **每件事只有一個家。** 專案、設定、決定的現況只寫在 wiki；常駐記憶只放一行指標；做事流程放 skill；當天發生的事寫在日記。
2. **能查的就查，不信筆記。** 排程、git、設定、port 這類能直接檢查的，代理人先查實際狀態；跟 wiki 不一樣，就當場改 wiki。
3. **每條記憶都附出處**：wiki 頁、skill、檔案，或「（使用者，日期）」。新條目由每晚整理把關；這是模型遵守的規則，不是資料庫強制的限制。
4. **原始對話永遠不丟。** Hermes 把每則訊息存在 `~/.hermes/state.db`，摘要漏掉的細節，到需要時再去裡面查，所以精簡記憶不會失去任何東西，前提是這個檔案還在（記得備份，見[限制](#限制)）。
5. **每晚自動整理**：讀當天日記、更新記憶和 wiki、精簡過長的條目，每晚都回報，沒事也講一聲。

## 整體架構

```mermaid
flowchart LR
  chat[對話] -->|白天| notes[日記<br/>memory/YYYY-MM-DD.md]
  chat -->|狀態一變就改| wiki[Wiki<br/>現況正本]
  chat -.->|Hermes 自動保存| log[(原始對話<br/>state.db)]
  notes -->|每晚整理| mem[MEMORY.md / USER.md<br/>一行指標]
  notes -->|每晚對帳| wiki
  mem -->|每輪載入| agent[代理人]
  wiki -->|需要時查| agent
  log -->|recall.py / funes| agent
```

代理人找資料的順序：實際狀態 → 常駐記憶 → wiki 和日記 → 原始對話。

| 元件 | 用途 | 需要 |
|---|---|---|
| `skill/` | skill `memory-kit`：白天的規則、查詢順序、搜尋指令 | Hermes |
| `skill/scripts/recall.py` | 唯讀的關鍵字搜尋，搜 `~/.hermes/state.db`（SQLite FTS5） | Python 3.9+ |
| `skill/scripts/funes.sh` | 選用：用 [funes](https://github.com/huggingface/funes) 對過去對話做語意搜尋 | funes 和它的 Hermes 轉換器 |
| `scripts/memory-curation.sh` | 每晚排程的前置腳本：列出新日記、先備份記憶 | bash |
| `templates/curation-prompt.md` | 每晚整理的規格（你可以自己改） | 夠強的模型 |
| `templates/wiki/` | wiki 起始範本：規則、索引、變更紀錄、範例頁 | Markdown（適合 Obsidian） |
| `scripts/wiki-lint.py` | 不用模型的 wiki 檢查：檔頭、太久沒更新、斷掉的連結、快到期的日期 | Python 3.9+ |
| `ask/` | 選用：「問記憶」profile，小模型零工具，根據你的筆記回答並附出處 | 任何相容 OpenAI 格式的端點（本機的也可以） |

## 需要什麼

- 有排程和 `memory` 工具的 Hermes Agent（在 Hermes 1.0.6 上開發和測試）。
- macOS 或 Linux、`bash`、Python 3.9 以上。不用另外裝 Python 套件。
- 每晚整理要在 Hermes 裡設定一個夠強的模型（見[整理要用什麼模型](#整理要用什麼模型)）。
- 選用：語意搜尋要 [funes](https://github.com/huggingface/funes)；「問記憶」要一個相容 OpenAI 格式的端點（本機的也可以）。

## 安裝

### 交給你的代理人裝

把下面這段貼給你的 Hermes 代理人。它會先問你三件事再安裝，需要你同意的步驟會留給你做。

```text
幫你自己安裝 hermes-memory-kit：https://github.com/oscarchiu/hermes-memory-kit
clone 到 ~/src/hermes-memory-kit，先讀 README.zh-TW.md 和 install.sh，讀完再動手。
安裝前先問我：
  1. 你的工作資料夾在哪（放 wiki/ 和 memory/ 的地方；沒有的話建議一個）；
  2. 每晚整理要用哪個模型、幾點跑、哪個時區；
  3. 選用的部分要不要裝（funes 語意搜尋、「問記憶」profile）。
接著先跑 ./install.sh --dry-run 給我看會做什麼，再正式跑。
在你的工作資料夾規則檔加上 memory-kit 那一行。
排程不要自己建：把完整的 `hermes cron create ...` 指令印出來，讓我自己跑。
最後簡短列出：裝了什麼、我還要做什麼、怎麼確認它有在運作。
```

### 自己動手裝

```sh
git clone https://github.com/oscarchiu/hermes-memory-kit.git ~/src/hermes-memory-kit
cd ~/src/hermes-memory-kit
./install.sh --workspace ~/agent-workspace     # 加 --dry-run 先預覽；加 --with-ask 安裝問記憶
```

工作資料夾就是放 `wiki/` 和 `memory/` 的地方，選定一次就好：同一個路徑也要填進下面排程的 `--workdir`，並且存在 `~/.hermes/memory-kit.env` 的 `MEMKIT_WORKSPACE`。兩邊不一樣的話，每晚整理會整理到錯的資料夾。

安裝程式會建立 `~/.hermes/memory-kit.env`，安裝 skill 和前置腳本，並在工作資料夾建好 `wiki/`、`memory/`、`memory-kit/`。它不會覆蓋你已經有的 wiki、設定和整理規格，也不會改 Hermes 設定或建排程。最後會印出接下來要做的事：

1. 在工作資料夾的規則檔（`.hermes.md` 或 `AGENTS.md`）加一行：
   `Memory: follow skill memory-kit. Write today's notes to memory/YYYY-MM-DD.md; current state lives in wiki/.`
2. 建立每晚的排程。`--model` 填你 Hermes 設定裡的模型名稱，請用最強的那個（見[整理要用什麼模型](#整理要用什麼模型)）；`--workdir` 一定要是上面的工作資料夾。
   ```sh
   hermes cron create "0 3 * * *" "Read memory-kit/curation-prompt.md in the workspace and do it." \
     --name "Nightly memory curation" --script memory-curation.sh --workdir ~/agent-workspace \
     --model <你最強的模型> --timezone "Asia/Taipei" --deliver local
   ```
3. 用 `hermes cron list` 找到排程的 id，用 `hermes cron run <id>` 先手動跑一次，再到 `~/.hermes/cron/output/<id>/` 看最新的那份報告。還沒有日記的話，它只會說今晚不用整理。

**用的不是預設 profile？** 就裝進那個 profile，之後每個指令也都指向它：`HERMES_HOME=~/.hermes/profiles/<名稱> ./install.sh …`，再用 `hermes -p <名稱> cron create …`（`cron list`、`cron run` 也要加 `-p <名稱>`）。不然排程會到錯的地方找腳本。

想手動檢查 wiki：`python3 <工作資料夾>/memory-kit/wiki-lint.py --all`（不加 `--all` 時，全部通過就什麼都不印）。

每次整理前都會先備份 `MEMORY.md`、`USER.md`（在 `~/.hermes/memory-kit/snapshots/`，保留最新 14 份）。要還原，複製回去就好。

### 已經有一份很長的 MEMORY.md？

安裝時不會搬移或改寫任何東西。從第一晚開始，每晚整理會一點一點把規則套到舊條目上（記憶超過目標時，每晚最多精簡 8 條）：先把細節搬到 wiki 頁，再把條目縮成一行指標。第一週請仔細看報告。

### 升級和移除

- **升級：** `git pull` 之後再跑一次 `./install.sh`。它會更新 skill 和腳本，保留你的設定、wiki 和整理規格。想要新的規則，就自己比對 `templates/curation-prompt.md` 和你那份。
- **移除：** `hermes cron remove <id>`；刪掉 `~/.hermes/skills/memory-kit`、`~/.hermes/scripts/memory-curation.sh`、`~/.hermes/memory-kit.env` 和 `~/.hermes/memory-kit/`（備份）；再把規則檔裡那一行拿掉。你的 wiki、日記和 `MEMORY.md` 都會原封不動。

### 選用：用 funes 做語意搜尋

[funes](https://github.com/huggingface/funes)（Hugging Face 做的，Apache-2.0 授權）是本機的混合搜尋加重新排序。換句話說過的內容，關鍵字搜尋找不到，它找得到。模型下載一次之後就全在本機跑。

1. 安裝 funes（照它的 README）。
2. Clone [funes-integrations](https://github.com/huggingface/funes-integrations)，裡面有 Hermes 用的轉換器。這個 kit 沒有把它包進來：那個 repo 沒有附授權條款，所以改成指向你自己的那一份。
3. 在 `~/.hermes/memory-kit.env` 設定 `MEMKIT_FUNES_CONVERT=<clone 的位置>/hermes/plugin/convert.py`。
4. 執行 `~/.hermes/skills/memory-kit/scripts/funes.sh index`，再用 `… recall "你的問題"` 查詢。第一次建索引時腳本會自動用多語模型（`--multilingual`），中英混寫也查得到。

索引裡是你的私人對話，預設放在 `~/.local/share/memory-kit/funes`。不要放進會同步或公開的資料夾。

### 選用：「問記憶」profile

另外開一個 Hermes profile，讓**沒有任何工具**的小模型回答「我們之前 X 是怎麼決定的」。它根據你的 wiki、日記、記憶和過去對話回答，每句都標出處。搜尋由外掛在每輪之前先做好，模型本身什麼都不能執行，所以就算筆記裡藏了指令，也沒有東西可以被利用。

1. `./install.sh --with-ask`（把 `ask.py` 複製到 `~/.hermes/memory-kit/`）。
2. 在 `~/.hermes/memory-kit.env` 設定 `MEMKIT_ASK_URL`、`MEMKIT_ASK_MODEL`。任何相容 OpenAI 格式的端點都可以；用本機的 llama.cpp 或 Ollama 就免費又私密。中文模型偶爾會冒出簡體字，可以設 `MEMKIT_OPENCC=s2tw`（需要安裝 OpenCC）。先測試：`python3 -I ~/.hermes/memory-kit/ask.py "問題"`。
3. 建 profile，關掉工具，裝上外掛：
   ```sh
   hermes profile create ask --no-skills --no-alias
   cp ask/SOUL.md ~/.hermes/profiles/ask/SOUL.md
   cp -R ask/plugin ~/.hermes/profiles/ask/plugins/memory-kit-ask
   hermes -p ask plugins enable memory-kit-ask
   ```
4. 關掉它的工具和記憶。零工具正是這個 profile 安全的原因，設完請確認有生效：
   ```sh
   hermes -p ask config set platform_toolsets.cli '[]'
   hermes -p ask config set memory.memory_enabled false
   hermes -p ask config set memory.user_profile_enabled false
   ```
   再把 profile 的模型指向你的端點（用 `config set` 設 `model.default`、`model.provider`、`model.base_url`）。如果你還從其他平台使用這個 profile，那個平台也要加一行同樣的 `platform_toolsets`。

## 整理要用什麼模型

每晚整理改寫的，是之後每一次對話都會讀的記憶，所以這裡最不能省。凌晨三點寫錯一條，隔天一整天都會照著錯的做。

**我們用的：** Claude Opus 5.5，2026 年 12 月起每晚跑，記憶大約 15,000 + 6,000 字元。比它小的模型我們沒有拿來跑過這個排程，所以給不出「最低要求」。不管換哪個模型，都需要：

- **工具呼叫要穩。** 它要用 `memory` 工具、改 wiki 檔案、跑 shell 指令（搜尋、git、`hermes cron list`）。
- **長規格也要照做。** 舊條目要改，不是另外加一條；寫之前要先查實際狀態；使用者沒說過的偏好不能自己推測。
- **上下文要夠大**，放得下規格、兩份記憶、當天的日記和它打開的 wiki 頁。忙的一天會到幾萬個 token。
- **你的語言要寫得好。** 它寫的每一條，之後每一輪對話都會讀到。

**用量：** 在我們的環境裡，一晚大約用掉 40 萬到 110 萬個快取輸入 token、5.5 萬到 9.5 萬個非快取輸入 token、5 千到 2.5 萬個輸出 token（2026 年 12 月，8 次）。我們用的是訂閱方案，所以給不出金額；請用你的供應商對快取和非快取輸入的價格自己換算。

**隱私：** 這套 kit 把東西都存在你的硬碟、也在本機搜尋，但整理用的模型會讀你的日記、記憶和 wiki 頁。用雲端模型的話，這些文字會跟其他 Hermes 對話一樣送到模型供應商。不能接受就用本機模型。

想試小模型或本機模型的話，第一週請仔細看報告；整理壞了，可以用 `~/.hermes/memory-kit/snapshots/` 的備份還原。白天的部分不需要強模型：`recall.py`、`wiki-lint.py`、funes 都不用模型，「問記憶」用本機約 30B 的模型就跑得很好。

## 平常怎麼用

- 代理人一邊工作一邊寫 `memory/YYYY-MM-DD.md`；狀態一變，就在同一輪改掉 wiki 對應頁。
- 每天早上收到一份整理報告：新增、更新、精簡、移除了什麼，對帳了哪些 wiki 頁。
- 代理人說「不記得」時，請它查原始紀錄：`recall.py search "<關鍵字>" --role user` 會找出你當時的原話。

## 為什麼不直接……

- **……讓 Hermes 的記憶一直長大？** 它每輪都會載入，而且有字數上限。塞滿細節之後就放不下新東西，舊的細節還會被拿來用。
- **……全部丟進向量資料庫？** 摘要會走樣，而且沒辦法在一個地方改正。wiki 可以改；需要證據時，原始對話也還留著原話。
- **……用雲端記憶服務？** 有些搜尋一定要 OpenAI 金鑰，有些會把你的對話存在它們的雲端。這套的儲存和索引都在你的硬碟，只有你選的模型會看到它要處理的文字。

## 限制

- 目前只支援 Hermes。概念可以用在別的代理人上，但腳本是讀 Hermes 的 `state.db`、用它的排程。
- 整理的品質看模型，而我們只在 Claude Opus 5.5 上跑過（見上面）。
- wiki 要靠寫的人守規則。每晚對帳能抓到大部分遺漏，但不是全部。
- 原始對話只跟 `~/.hermes/state.db` 一樣安全。請備份它（用 `sqlite3 state.db ".backup 'copy.db'"`，Hermes 執行中不要直接複製檔案），也不要清掉以後可能還想搜的舊對話。

## 致謝

這套規則是一個人和一個代理人從 2026 年 10 月起每天使用、慢慢磨出來的。
語意搜尋：Hugging Face 的 [funes](https://github.com/huggingface/funes)。

## 授權

MIT，見 [LICENSE](LICENSE)。
