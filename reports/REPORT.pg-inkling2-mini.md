# Inkling-2-Mini 在 PostgreSQL 版 Contoso benchmark 的結果

本報告依照官方 [`REPORT.md`](../archive/paper-2026-04-22/REPORT.md) 第 2 節及 [`REPORT.pg-gemma.md`](./REPORT.pg-gemma.md) 的統計方式整理，並把 `thinkingmachines/Inkling-2-Mini`、Gemma 4 26B 與論文的 6 個系統放在同一張表比較。統計方式如下：

- 指標用 analytical verdict（並於 2.6 節補充 strict verdict）。
- 準確率附 95 % Wilson CI。
- 系統之間用雙尾精確 McNemar 檢定做逐題配對比較。
- n = 99，排除 q33（標準 SQL 在 PostgreSQL statement timeout 內逾時）。

## 0 設定差異

本次的設定與官方論文及 Gemma 4 實驗的差異如下：

| 項目 | 官方論文（Claude、GPT） | Gemma 4 26B（`REPORT.pg-gemma.md`） | 本次（Inkling-2-Mini） |
|---|---|---|---|
| 資料庫 | ClickHouse（Kaggle `bhanuthakurr/cleaned-contoso-dataset`） | PostgreSQL 17（`lohas1107/contoso:pg-cube-1.0.0`） | 同左（PostgreSQL 17） |
| 生成方式 | **single-shot**，模型輸出一段 SQL | **agentic**（Open WebUI native tool loop 呼叫 `run_sql`，最多 15 輪） | 同左（Open WebUI native tool loop，concurrency=2） |
| 模型和推論 | Claude CLI、Codex CLI（reasoning effort = medium） | `google/gemma-4-26B-A4B-it`（vLLM 0.25.1，Nebius H200 spot，32K context） | `thinkingmachines/Inkling-2-Mini`（vLLM nightly `vllm/vllm-openai:nightly`，Nebius H200 spot `preemptible=True`，65536 context，`--reasoning-parser inkling --tool-call-parser inkling --enable-auto-tool-choice`，啟用 bundled `dspark` speculative decoding） |
| Judge | Claude Sonnet 4.6 | Claude Sonnet 4.6 / 5.5 | **`Gemini 4 Carbon (Medium)`**（`agy_cli`，因 Claude 第三方配額達上限而改用 Gemini） |

以下項目與官方相同：

- 100 道題目，每題附 PostgreSQL 版的標準 SQL。
- semantic layer 的內容（`datasets/postgres/semantic_layer.md`）。
- prompt 結構與判定規則。

**限制：** 本次除了生成方式（agentic 對 single-shot）與資料庫引擎不同外，judge 亦改用 `Gemini 4 Carbon (Medium)`。因此與論文系統及 Gemma 4 的跨模型比較僅作參考；最嚴謹的比較是 Inkling-2-Mini 內部的 **+Sem 對 raw** 配對檢定。

## 2 Results

### 2.1 Headline accuracy table

| System | Analytical accuracy | 95 % Wilson CI | Mean latency | Mean tokens in | Mean tokens out |
|---|---|---|---|---|---|
| **Sonnet 4.6 + Sem** | **68.7 %** | [59.0, 77.0] | 11.4 s | 17 309 | 440 |
| **GPT-5.4 + Sem** | **68.7 %** | [59.0, 77.0] | 14.7 s | 18 958 | 284 |
| **Gemma 4 26B + Sem** † | **67.7 %** | [58.0, 76.1] | 19.4 s | 15 253 | 424 |
| **Opus 4.7 + Sem** | **67.7 %** | [58.0, 76.1] | 8.7 s | 23 322 | 271 |
| **Inkling-2-Mini + Sem** ‡ | **63.6 %** | [53.8, 72.4] | 18.1 s | 41 762 | 2 349 |
| Opus 4.7 raw | 50.5 % | [40.8, 60.1] | 8.1 s | 19 123 | 230 |
| Sonnet 4.6 raw | 46.5 % | [37.0, 56.2] | 9.6 s | 14 370 | 305 |
| GPT-5.4 raw | 45.5 % | [36.0, 55.2] | 15.6 s | 16 598 | 313 |
| **Inkling-2-Mini raw** ‡ | **45.5 %** | [36.0, 55.2] | 23.8 s | 35 233 | 3 095 |
| Gemma 4 26B raw † | 44.4 % | [35.0, 54.3] | 13.4 s | 9 745 | 419 |

n = 99 (q33 excluded — reference exceeds statement timeout).

- † PG＋agentic 結果（`REPORT.pg-gemma.md`，run `pg-raw-20261112`）。
- ‡ 本次 PG＋agentic 結果（run `inkling2-mini-pg-agentic-owui`，judge: `Gemini 4 Carbon (Medium)`）。

Inkling-2-Mini 的指標重點：

- **延遲：** 加上 semantic layer 後，平均延遲從 **23.8 s 降到 18.1 s**（-24 %），因為平均 tool 回合數從 10.26 降到 6.20。
- **tokens：** 累計輸入 token 較高（raw 35.2 K、+Sem 41.8 K），主因是 Inkling-2-Mini 在每一題都會主動呼叫 `run_sql` 驗證資料（0 題跳過 tool），加上推理輸出（平均 2.3 K–3.1 K tokens out）。

### 2.2 Within-model: semantic layer vs raw DDL

McNemar's `b` = "+Sem passes, raw fails"; `c` = "raw passes, +Sem fails".

| Model | b / c | p-value (two-sided exact) | Δ accuracy |
|---|---|---|---|
| Opus 4.7 | 22 / 5 | **0.0015 \*\*** | + 17.2 pp |
| Sonnet 4.6 | 30 / 8 | **0.0005 \*\*\*** | + 22.2 pp |
| GPT-5.4 | 27 / 4 | **< 0.0001 \*\*\*** | + 23.2 pp |
| Gemma 4 26B † | 27 / 4 | **< 0.0001 \*\*\*** | + 23.2 pp |
| **Inkling-2-Mini ‡** | **27 / 9** | **0.0039 \*\*** | **+ 18.2 pp** |

Inkling-2-Mini 加上 semantic layer 後，analytical 準確率從 **45.5 % 提升到 63.6 %（+18.2 pp，McNemar exact p = 0.0039 \*\*）**，提升幅度落在官方前沿模型區間（+17.2 到 +23.2 pp）之內，再次驗證 semantic layer 在小型開源 Looped-MoE 模型（~3.4B 啟用參數）上同樣具有顯著正向效果。

### 2.4 Cost and latency with the semantic layer

| Configuration | Latency | Tokens in | Tokens out |
|---|---|---|---|
| Opus 4.7 + Sem | 8.7 s | 23.3 K | 271 |
| Sonnet 4.6 + Sem | 11.4 s | 17.3 K | 440 |
| GPT-5.4 + Sem | 14.7 s | 19.0 K | 284 |
| **Inkling-2-Mini + Sem** ‡ | **18.1 s** | **41.8 K** | **2 349** |
| Gemma 4 26B + Sem † | 19.4 s | 15.3 K | 424 |

- **GPU 成本：** 自架於 Nebius Serverless AI Preemptible H200（`gpu-h200-sxm` / `1gpu-16vcpu-200gb`，約 $0.79/hr 按秒計費），透過 `lifecycle.before_run` / `after_run` 自動開關機。整輪 200 題（raw 100 + semantic 100，concurrency=2）含冷啟動約 43 分鐘 GPU 時間（約 **$0.57**），完成後即自動停止至 `STOPPED`（閒置 GPU 費用 $0/hr，僅保留 60 GiB cache FS 約 $4.80/mo）。

### 2.5 By difficulty tier (analytical)

| Tier | N | Opus + Sem | Sonnet + Sem | GPT-5.4 + Sem | Gemma + Sem † | **Inkling-2-Mini + Sem ‡** | **Inkling-2-Mini raw ‡** |
|---|---|---|---|---|---|---|---|
| simple | 20 | 95.0 % | 95.0 % | 100.0 % | 95.0 % | **100.0 %** (20/20) | **100.0 %** (20/20) |
| medium | 20 | 75.0 % | 70.0 % | 65.0 % | 70.0 % | **65.0 %** (13/20) | 50.0 % (10/20) |
| complex | 20 | 70.0 % | 75.0 % | 70.0 % | 75.0 % | **50.0 %** (10/20) | 40.0 % (8/20) |
| advanced | 19 | 42.1 % | 52.6 % | 52.6 % | 57.9 % | **47.4 %** (9/19) | 26.3 % (5/19) |
| expert | 20 | 55.0 % | 50.0 % | 55.0 % | 40.0 % | **55.0 %** (11/20) | 10.0 % (2/20) |

- **亮點：** 在 **Simple**（100 %）與 **Expert**（55.0 %，從 raw 的 10.0 % 暴增 +45 pp，追平 Opus 4.7 與 GPT-5.4）表現非常突出；主要落後在 **Complex**（50 % vs 前沿模型 70–75 %）。

### 2.6 Strict verdict（補充）

| System | Strict accuracy | 95 % Wilson CI |
|---|---|---|
| Sonnet 4.6 + Sem | 61.6 % | [51.8, 70.6] |
| Opus 4.7 + Sem | 57.6 % | [47.7, 66.8] |
| GPT-5.4 + Sem | 53.5 % | [43.8, 63.0] |
| **Inkling-2-Mini + Sem** ‡ | **44.4 %** (44/99) | [35.0, 54.3] |
| Opus 4.7 raw | 40.4 % | [31.3, 50.3] |
| Sonnet 4.6 raw | 40.4 % | [31.3, 50.3] |
| Gemma 4 26B + Sem † | 39.4 % | [30.3, 49.2] |
| GPT-5.4 raw | 37.4 % | [28.5, 47.2] |
| **Inkling-2-Mini raw** ‡ | **32.3 %** (32/99) | [23.9, 42.0] |
| Gemma 4 26B raw † | 31.3 % | [23.0, 41.0] |

在 strict verdict 下，Inkling-2-Mini + Sem 達到 **44.4 %**（高於 Gemma 4 + Sem 的 39.4 %），且 +Sem 對 raw 的配對提升同樣達統計顯著（`b / c = 16 / 4`，**p = 0.0118 \***，+12.1 pp）。

## 3 Notes

- **Agent 行為：** 平均 tool 回合數從 raw 的 **10.26** 顯著下降到 +Sem 的 **6.20**，且 `no final SQL in answer` 錯誤從 raw 的 14 題降到 +Sem 的 6 題（`ok` 題數從 69 題提升到 76 題）。
- **Endpoint 生命週期：** 實驗由 `experiments/inkling2-mini-pg-agentic-owui.yaml` 驅動，`before_run` 自動啟動 `aiendpoint-e00x0eqaptjh2x3d9a` 並同步 Open WebUI，`after_run` 自動停止並確認狀態為 `STOPPED`。
- **重現方式：**

  ```bash
  uv run --env-file .env cube eval experiments/inkling2-mini-pg-agentic-owui.yaml \
    --run-id inkling2-mini-pg-agentic-owui
  uv run --env-file .env cube report inkling2-mini-pg-agentic-owui
  ```
