"""Cross-check the sheet, piles, steelwork and the mud line in studio light."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'formwork_dfkit'))
from colors import compare
if __name__=='__main__':
    compare('068',[('folded sheet','entry',(174,168,392,249),(245,177,481,249)),
      ('crown','entry',(227,180,240,244),(264,188,275,257)),
      ('retained face','back',(748,175,1068,368),(157,173,540,411)),
      ('waler','entry',(167,142,228,153),(244,139,324,151)),
      ('upright','entry',(143,182,155,272),(208,184,222,285)),
      ('rust','entry',(85,460,468,500),(123,545,595,592)),
      ('plate','entry',(104,139,123,153),(151,135,176,157)),
      ('return','left',(297,817,326,876),(372,226,390,281))])
