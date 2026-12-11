# 数据和读板契约

## 采集和覆盖

`fit`、`intake` 的输入包含 `revision` 和 `shards`。每片包含 `label` 和 `captures`。采集记录有 `capture`、`revision`、`mark`、`station`、`state`、`count`。`confirmed` 计入曝光，`qualification` 用于独立复核，`discarded` 和 `blank` 保留为排查状态。空位记录 `mark` 为 `null` 且 `count` 为零。相同版本和采集身份的相同重发只保留一次。不同证据的重发会拒绝。

`fit` 返回 `sightings`、`one_seen`、`coverage_gap`、每个印记的质量和来源片段。`coverage_gap` 是简化的单见比例。零有效曝光返回空值。`station-shares`、`station-support` 和 `qualify` 保留按站点及独立复核的检查入口。

## 离线卡和扫描

`stage` 接收参考页，页有 `id`、`mark`、`box`、`revision`、四个整数 `pattern` 和页签名。`pack` 接收卡号、校准结果、种子词条、有限 `slots`、补充词条和参考页。卡片包含校准指纹、版本、词条位置、参考页和自身指纹。`pack` 只接受当前版本和已有确认支持的词条，卡内页位不足时拒绝。`kit`、`kit-diff`、`kit-instructions` 可查询卡内容。

`scan` 接收 `kit`、物品 `object`、`mark` 和可选四格 `observed`。单一词条直接指定盒位。多盒候选使用同版、同印记和相同四格读数定位盒位。无法确定盒位时生成 `manual-comparison`。可用 `basis-check` 复核已发票据涉及的参考页是否随卡。`read` 回读原始收件票，`floor` 给出已领盒位和待对照物件，`pick-sheet` 形成按盒位的实物单。

票据用 `kit_stamp`、物件身份和签名绑定。相同物件重试返回同一票据，改变现场读数则拒绝。`transfer-check` 对实际吊运和已签领盒位核对。`mailbag` 导出卡和所有实际读证，接收端用 `review-mailbag` 检查卡、读证和物件身份仍相符。SQLite 台账按卡号和物件保存原始票据，重启后仍可读回。

HTTP 使用 `POST /desk/<动作>`，请求体声明 `application/json`。请求需有单一合法 `Content-Length`，超过容量、截断、非法 UTF-8 或重复 JSON 键分别被拒。`GET /healthz` 和 `GET /routes` 提供服务状态和动作列表。
