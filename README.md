# Formcase 离线拓片检索台

Formcase 把多采集站的拓片曝光记录汇成字模覆盖报告，再将确认过的词条和参考校图装入有限页位的离线卡。无网登记台按携带的卡片和真实现场读数给入库物品出盒位或留在对照台。

## 本机运行

使用 Python 3.11 标准库。

```sh
export PYTHONPATH=src
python3 -m unittest discover -s tests -v
python3 -m formcase demo
python3 -m formcase bench --rows 251 --repeat 4
python3 -m formcase fuzz --rounds 32
python3 -m formcase serve
```

运行 HTTP 服务后，查询健康状态和实际接口。

```sh
curl -fsS http://127.0.0.1:22380/healthz
curl -fsS http://127.0.0.1:22380/routes
curl -fsS -H 'Content-Type: application/json' --data-binary @examples/captures.json http://127.0.0.1:22380/desk/fit
```

也可以在本机从文件或 stdin 进入相同的操作链。

```sh
mkdir -p var
python3 -m formcase fit --input examples/captures.json > var/fit.json
python3 -m formcase stage --input examples/reference.json > var/reference.json
python3 -c 'import json; from pathlib import Path; load=lambda p: json.loads(Path(p).read_text()); print(json.dumps(dict(kit="portable-4", slots=1, calibration=load("var/fit.json"), base={"chisel":["box-c"],"punch":["box-p","box-q"]}, words={}, proofs=[load("var/reference.json")])))' > var/kit.json
python3 -m formcase pack --input var/kit.json
python3 -m formcase scan --input examples/scan.json
python3 -m formcase read --input examples/scan.json
python3 -m formcase floor --input examples/scan.json
```

`--archive` 在动作前指定 SQLite 台账文件。`fit` 给出全局曝光质量和单见比例。`intake` 检查重发与冲突，`kit` 读回卡片签名，`mailbag` 导出原始读证，`archive-health` 检查本地台账。

编制离线卡的正常入口是 `compile-kit`：给卡号、采集批、种子词条、追加词条、参考页、页位和该班的预计读数，程序自行选定实带内容并封存依据与取舍。`kit-plan` 读回该方案。

```sh
python3 -m formcase --archive var/desk.sqlite fit --input examples/field/batch-whole.json > var/fit.json
python3 -m formcase --archive var/desk.sqlite stage --input examples/reference.json
python3 -c 'import json,sys; fit,kit,book=(json.load(open(p)) for p in sys.argv[1:]); print(json.dumps(dict(kit,shipment=book,calibration=fit)))' \
  var/fit.json examples/field/kit.json examples/field/batch-whole.json > var/compile.json
python3 -m formcase --archive var/desk.sqlite compile-kit --input var/compile.json
python3 -m formcase --archive var/desk.sqlite scan --input examples/scan.json
python3 -m formcase --archive var/desk.sqlite read --input examples/scan.json
python3 -m formcase --archive var/desk.sqlite kit-plan --input <(echo '{"kit":"portable-4"}')
```

`examples/field/replay.sh` 从同一份日志的整包和不均匀切片各走一次签发、扫码和回读，再验证未随卡的主站参考页不能授权、独立携带该页可以授权，以及原票重启后的去向。

## 资料

- [数据和读板契约](docs/SPEC.md)
- [各业务层和台账](docs/DESIGN.md)

## 容器运行

```sh
docker compose up --build -d
curl -fsS http://127.0.0.1:22380/healthz
docker compose down
```
