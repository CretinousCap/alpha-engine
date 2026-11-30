"""Generate an unsaved Pine research strategy. The baseline stays byte-identical."""
from pathlib import Path
import sys
root = Path(__file__).parent
base = (root/"rme-v1.pine").read_text()
fp = (root/"footprint.pine").read_text().split('f=request.',1)[1].split('plot(nd',1)[0]
features = {
    "Normalised delta":"nd", "Rolling delta":"math.sum(delta,5)",
    "CVD slope":"math.sum(delta,5)/5",
    "Divergence":"ready and (close-close[1])*nd<0 ? nd : na",
    "Ineffective buying":"ready and nd>=0.25 and displacement<0.25*nd ? -1 : 0",
    "Ineffective selling":"ready and nd<=-0.25 and displacement>0.25*nd ? 1 : 0",
    "POC migration":"poc-poc[1]",
    "Stacked imbalances":"(buy>=3 ? 1 : 0)-(sell>=3 ? 1 : 0)",
    "Signed ER":"(close-close[10])/math.sum(math.abs(ta.change(close)),10)",
}
block = 'f=request.'+fp
for i,(name,expr) in enumerate(features.items()):
    block += f'useFeature{i}=input.bool(false,"{name} exit")\nfeature{i}={expr}\n'
block += 'bool experimentalExit = '+' or '.join(f'(useFeature{i} and posDir * feature{i} < 0)' for i in range(len(features)))+'\n'
base = base.replace('string reason =',block+'string reason =').replace('? "Peak decay" : ""','? "Peak decay" : experimentalExit ? "Experimental pressure" : ""')
base = base.replace('var float peak = na','decaySource=input.string("stock","Retention source",options=["stock","sector","relative"])\ndecayValue=decaySource=="stock"?stockFast:decaySource=="sector"?sectorFast:relative\nvar float peak = na').replace('posDir * nz(stockFast)','posDir * nz(decayValue)').replace('validStock and peak > deadband and posDir * stockFast','not na(decayValue) and peak > deadband and posDir * decayValue')
with Path(sys.argv[1]).open('x') as out:
    out.write(base.replace('strategy("RME Midday Strategy v1"', 'strategy("Midday research exits"'))
