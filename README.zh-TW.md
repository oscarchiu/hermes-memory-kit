# hermes-memory-kit

[English](README.md)

給 [Hermes Agent](https://hermes-agent.nousresearch.com/) 用的長期記憶系統。它讓記憶保持精簡、保持最新，每一條都查得到出處。全部在本機運作：不用 API 金鑰、不用雲端服務，也不綁特定廠商。唯一需要的模型，就是你的代理人本來在用的那個。

它主要是一套規則，再加上大約 1,000 行腳本，讓規則能真的照著跑：

1. **每件事只有一個家。** 專案、設定、決定的現況只寫在 wiki；常駐記憶只放一行指標；做事流程放 skill；當天發生的事寫在日記。
2. **能查的就查，不信筆記。** 排程、git、設定、port 這類能直接檢查的，代理人先查實際狀態；跟 wiki 不一樣，就當場改 wiki。
3. **每條記憶都附出處**：wiki 頁、skill、檔案，或「（使用者，日期）」。
4. **原始對話永遠不丟。** 摘要漏掉的細節，到需要時再去原始紀錄裡查，所以精簡記憶不會失去任何東西。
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

## 安裝

```sh
git clone <這個 repo> ~/src/hermes-memory-kit
cd ~/src/hermes-memory-kit
./install.sh --workspace ~/agent-workspace     # 加 --dry-run 先預覽；加 --with-ask 安裝問記憶
```

安裝程式會建立 `~/.hermes/memory-kit.env`，安裝 skill 和前置腳本，並在工作資料夾建好 `wiki/`、`memory/`、`memory-kit/`。它不會覆蓋你已經有的 wiki、設定和整理規格，也不會改 Hermes 設定或建排程。最後會印出接下來要做的事：

1. 在工作資料夾的規則檔（`.hermes.md` 或 `AGENTS.md`）加一行：
   `Memory: follow skill memory-kit. Write today's notes to memory/YYYY-MM-DD.md; current state lives in wiki/.`
2. 建立每晚的排程：
   ```sh
   hermes cron create "0 3 * * *" "Read memory-kit/curation-prompt.md in the workspace and do it." \
     --name "Nightly memory curation" --script memory-curation.sh --workdir ~/agent-workspace \
     --timezone "Asia/Taipei" --deliver local
   ```
   這個排程請用你最強的模型（見[整理要用什麼模型](#整理要用什麼模型)）。
3. 先手動跑一次（`hermes cron run <id>`），再到 `~/.hermes/cron/output/<id>/` 看報告。

每次整理前都會先備份 `MEMORY.md`、`USER.md`（在 `~/.hermes/memory-kit/snapshots/`，保留最新 14 份）。要還原，複製回去就好。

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
   再把這個 profile 指向你的模型，並關掉它的工具和記憶（`hermes -p ask config set …`，見 Hermes 文件）。

## 整理要用什麼模型

每晚整理改寫的，是之後每一次對話都會讀的記憶，所以這裡最不能省。凌晨三點寫錯一條，隔天一整天都會照著錯的做。

**我們用的：** Claude Opus 5.5，2026 年 12 月起每晚跑，記憶大約 15,000 + 6,000 字元。比它小的模型我們沒有拿來跑過這個排程，所以給不出「最低要求」。不管換哪個模型，都需要：

- **工具呼叫要穩。** 它要用 `memory` 工具、改 wiki 檔案、跑 shell 指令（搜尋、git、`hermes cron list`）。
- **長規格也要照做。** 舊條目要改，不是另外加一條；寫之前要先查實際狀態；使用者沒說過的偏好不能自己推測。
- **上下文要夠大**，放得下規格、兩份記憶、當天的日記和它打開的 wiki 頁。忙的一天會到幾萬個 token。
- **你的語言要寫得好。** 它寫的每一條，之後每一輪對話都會讀到。

想試小模型或本機模型的話，第一週請仔細看報告；整理壞了，可以用 `~/.hermes/memory-kit/snapshots/` 的備份還原。白天的部分不需要強模型：`recall.py`、`wiki-lint.py`、funes 都不用模型，「問記憶」用本機約 30B 的模型就跑得很好。

## 平常怎麼用

- 代理人一邊工作一邊寫 `memory/YYYY-MM-DD.md`；狀態一變，就在同一輪改掉 wiki 對應頁。
- 每天早上收到一份整理報告：新增、更新、精簡、移除了什麼，對帳了哪些 wiki 頁。
- 代理人說「不記得」時，請它查原始紀錄：`recall.py search "<關鍵字>" --role user` 會找出你當時的原話。

## 為什麼不直接……

- **……讓 Hermes 的記憶一直長大？** 它每輪都會載入，而且有字數上限。塞滿細節之後就放不下新東西，舊的細節還會被拿來用。
- **……全部丟進向量資料庫？** 摘要會走樣，而且沒辦法在一個地方改正。wiki 可以改；需要證據時，原始對話也還留著原話。
- **……用雲端記憶服務？** 有些搜尋一定要 OpenAI 金鑰，有些會把你的對話送上雲端。這套全部留在你的硬碟。

## 限制

- 目前只支援 Hermes。概念可以用在別的代理人上，但腳本是讀 Hermes 的 `state.db`、用它的排程。
- 整理的品質看模型，而我們只在 Claude Opus 5.5 上跑過（見上面）。
- wiki 要靠寫的人守規則。每晚對帳能抓到大部分遺漏，但不是全部。

## 致謝

這套規則是一個人和一個代理人從 2026 年 10 月起每天使用、慢慢磨出來的。
語意搜尋：Hugging Face 的 [funes](https://github.com/huggingface/funes)。

## 授權

MIT，見 [LICENSE](LICENSE)。
