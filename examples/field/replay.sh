#!/bin/sh
# Replay the capture -> issue -> field-pickup chain from one log, twice, and
# then probe the locked-ticket rules.  Run from the repository root:
#   sh examples/field/replay.sh
set -eu
export PYTHONPATH=src
work=var/replay
rm -rf "$work"
mkdir -p "$work"

fit () { python3 -m formcase --archive "$1" fit --input "$2"; }
step () { python3 -m formcase --archive "$1" "$2" --input "$3"; }

echo '== 1. normal release from the whole log =='
fit  "$work/whole.sqlite"  examples/field/batch-whole.json  > "$work/whole-fit.json"
step "$work/whole.sqlite"  stage      examples/reference.json > /dev/null
python3 - "$work/whole-fit.json" examples/field/kit-wide.json examples/field/batch-whole.json > "$work/whole-kit.json" <<'PY'
import json, sys
fit, kit, book = (json.load(open(path, encoding='utf-8')) for path in sys.argv[1:])
print(json.dumps(dict(kit, shipment=book, calibration=fit), sort_keys=True))
PY
step "$work/whole.sqlite" compile-kit "$work/whole-kit.json" > "$work/whole-plan.json"
step "$work/whole.sqlite" scan        examples/scan.json        > "$work/whole-scan.json"
step "$work/whole.sqlite" read        examples/scan.json        > "$work/whole-read.json"
cmp "$work/whole-scan.json" "$work/whole-read.json"

echo '== 2. same log cut into uneven slices =='
fit  "$work/sliced.sqlite" examples/field/batch-sliced.json > "$work/sliced-fit.json"
step "$work/sliced.sqlite" stage      examples/reference.json  > /dev/null
python3 - "$work/sliced-fit.json" examples/field/kit-wide.json examples/field/batch-sliced.json > "$work/sliced-kit.json" <<'PY'
import json, sys
fit, kit, book = (json.load(open(path, encoding='utf-8')) for path in sys.argv[1:])
print(json.dumps(dict(kit, shipment=book, calibration=fit), sort_keys=True))
PY
step "$work/sliced.sqlite" compile-kit "$work/sliced-kit.json" > "$work/sliced-plan.json"
step "$work/sliced.sqlite" scan        examples/scan.json         > "$work/sliced-scan.json"
step "$work/sliced.sqlite" read        examples/scan.json         > "$work/sliced-read.json"
python3 - "$work" <<'PY'
import json, sys
work = sys.argv[1]
load = lambda name: json.load(open(f'{work}/{name}', encoding='utf-8'))
for field in ('kit', 'plan'):
    assert load(f'whole-plan.json')[field] == load(f'sliced-plan.json')[field], field
for name in ('scan', 'read'):
    assert load(f'whole-{name}.json') == load(f'sliced-{name}.json'), name
print('whole and sliced agree on card, plan, ticket and read-back')
PY

echo '== 3. card approved but the matching page was left at the master =='
fit  "$work/pending.sqlite" examples/field/batch-whole.json > "$work/pending-fit.json"
step "$work/pending.sqlite" stage examples/reference.json > /dev/null
python3 - "$work/pending-fit.json" examples/field/kit.json examples/field/batch-whole.json > "$work/pending-kit.json" <<'PY'
import json, sys
fit, kit, book = (json.load(open(path, encoding='utf-8')) for path in sys.argv[1:])
print(json.dumps(dict(kit, shipment=book, calibration=fit), sort_keys=True))
PY
step "$work/pending.sqlite" compile-kit "$work/pending-kit.json" > "$work/pending-plan.json"
step "$work/pending.sqlite" scan examples/scan.json > "$work/pending-scan.json"
python3 - "$work/pending-scan.json" <<'PY'
import json, sys
slip = json.load(open(sys.argv[1], encoding='utf-8'))
assert (slip['outcome'], slip['reason'], slip['box']) == ('manual-comparison', 'reference-unresolved', None), slip
print('matching master page did not authorize the card; ticket stays pending')
PY

echo '== 4. the same page independently carried =='
fit  "$work/carried.sqlite" examples/field/batch-whole.json > "$work/carried-fit.json"
step "$work/carried.sqlite" stage examples/reference.json > /dev/null
python3 - "$work/carried-fit.json" examples/field/kit-page.json examples/field/batch-whole.json > "$work/carried-kit.json" <<'PY'
import json, sys
fit, kit, book = (json.load(open(path, encoding='utf-8')) for path in sys.argv[1:])
print(json.dumps(dict(kit, shipment=book, calibration=fit), sort_keys=True))
PY
step "$work/carried.sqlite" compile-kit "$work/carried-kit.json" > "$work/carried-plan.json"
step "$work/carried.sqlite" scan examples/scan.json > "$work/carried-scan.json"
python3 - "$work/carried-scan.json" <<'PY'
import json, sys
slip = json.load(open(sys.argv[1], encoding='utf-8'))
assert (slip['outcome'], slip['box'], slip['reference']) == ('retrieve', 'box-p', 'reference-punch'), slip
print('carried page authorizes box-p')
PY

echo '== 5. original ticket after a restart =='
step "$work/pending.sqlite" read examples/scan.json > "$work/pending-read.json"
cmp "$work/pending-scan.json" "$work/pending-read.json"
echo 'original pending slip survives a fresh process and the same archive'

echo '== 6. field floor shows what the slot policy did =='
echo '{"kit": "portable-4"}' | python3 -m formcase --archive "$work/pending.sqlite" floor
echo '{"kit": "portable-4"}' | python3 -m formcase --archive "$work/carried.sqlite" floor
echo '{"kit": "portable-4"}' | python3 -m formcase --archive "$work/pending.sqlite" kit-plan
