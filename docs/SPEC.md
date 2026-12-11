# 数据和读板契约

## 采集和覆盖

`fit`、`intake` 的输入包含 `revision` 和 `shards`。每片包含 `label` 和 `captures`。采集记录有 `capture`、`revision`、`mark`、`station`、`state`、`count`。`confirmed` 计入曝光，`qualification` 用于独立复核，`discarded` 和 `blank` 保留为排查状态。空位记录 `mark` 为 `null` 且 `count` 为零。相同版本和采集身份的相同重发只保留一次。不同证据的重发会拒绝。采集身份是 `revision` 与 `capture` 的组合，因此同一身份的异版记录是另一条证据，不合并、不冲突。

`fit` 返回 `sightings`、`one_seen`、`coverage_gap`、每个印记的质量、来源片段和 `stations`。先合并全批 `confirmed` 的正整数 `count`，再计算只见过一次的印记数 `N1` 与总见次 `N`。`coverage_gap` 是精确分数 `N1/N`，以最简分数字符串给出；零有效曝光时为 `null`。分片、重排、任意拆片、重复送达同一日志都得到同一结果。`fragments` 是逐片诊断，`stations` 是逐站点诊断，`coverage_gap` 不按片累加。`station-shares`、`station-support` 和 `qualify` 保留按站点及独立复核的检查入口。

## 离线编制

`compile-kit` 是编制离线卡的正常入口。输入为卡号 `kit`、采集批 `shipment`、固定种子词条 `base`、可追加词条 `words`、已校参考页 `proofs`（页号或已签名页）、可用页位 `slots`，以及该班实际预计登记的实物读数 `readings`（`object`、`mark`、可选四格 `observed`）。

程序先按上面的规则核对采集批：`coverage_gap` 为 `null` 时以 `unknown-coverage` 阻止签发；大于 `1/4` 时以 `coverage-gap` 阻止签发，恰好 `1/4` 可签发。两种阻止都返回 `diagnostics`，保留分片与站点诊断。

可签发的批次由程序自行决定携带哪些页，而不是照单全收。只有确认支持达到两见、且能在预计读数中起作用的候选词条会入带；参考页必须同版、其 `box` 属于该印记的候选盒位、且该印记有预计读数。每个新增词条或参考页占一个完整页位。程序按“本轮新增有效盒位最多、页位最省”挑选，并在 `plan` 中封存 `basis`（依据）、`words_rejected` 与 `pages_rejected`（取舍及原因）和 `forecast`（每条读数的预测判定）。

是否携带词条页还是校图页是程序策略，当前为 `direct-word-first`：当一个词条页和一个校图页各能处理一件预计物件而只剩一个页位时，先带走词条页；单一有效词条的实物可直接出盒位，不需要光学凭据。此时带校图页的物件留在对照台，`forecast` 与 `manual` 明示。若候选词条只给多盒、或干脆不提供词条候选，同一求解会选校图页，结果是对照台上的物件互换。`kit-plan` 读回封存的 `plan` 与该卡冻结的 `batch` 诊断。

`pack` 仍是底层的直接装卡入口，只做版本、支持、页位和参考页归属校验，不代替编制。

## 离线卡和扫描

`stage` 接收参考页，页有 `id`、`mark`、`box`、`revision`、四个整数 `pattern` 和页签名。卡片包含校准指纹、版本、词条位置、参考页和自身指纹。`pack` 只接受当前版本和已有确认支持的词条，卡内页位不足时拒绝。`kit`、`kit-diff`、`kit-instructions` 可查询卡内容。

`scan` 接收 `kit`、物品 `object`、`mark` 和可选四格 `observed`。单一词条直接指定盒位。多盒候选只使用该卡实际携带的页：同版、同印记、页自身签名有效、`box` 在候选内，且四格读数与该页完全一致；只有唯一盒位得到确认时才签发领用单。主站另存的参考页不参与判定，不得替未随卡的页授权。无法确定盒位时生成 `manual-comparison`，原因为 `mark-unlisted` 或 `reference-unresolved`。`manual-review` 把前者列为待加词页、后者列为待加校图页。

票据用 `kit_stamp`、物件身份和签名绑定，台账同时封存签发时的整张卡。相同物件重试返回同一票据，改变现场读数则拒绝。此后换卡、主站补存参考图或重启，`read`、`floor`、`mailbag`、`receipts` 都通过封存的旧卡读回原票的盒位或待校原因，不会追补不同领用单。`pick-sheet` 形成按盒位的实物单，`transfer-check` 对实际吊运和已签领盒位核对。

HTTP 使用 `POST /desk/<动作>`，请求体声明 `application/json`。请求需有单一合法 `Content-Length`，超过容量、截断、非法 UTF-8 或重复 JSON 键分别被拒。`GET /healthz` 和 `GET /routes` 提供服务状态和动作列表。
