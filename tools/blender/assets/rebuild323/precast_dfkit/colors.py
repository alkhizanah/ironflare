"""Studio check of the sawn face, mould skin, spacer, and lifting eye."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'formwork_dfkit'))
from colors import compare
if __name__=='__main__':
    compare('070',[('fascia','entry',(281,149,543,170),(281,289,492,304)),
      ('middle','entry',(265,205,441,223),(266,334,459,347)),
      ('lower','entry',(329,263,525,276),(264,379,460,393)),
      ('packing','entry',(153,289,191,303),(149,405,177,414)),
      ('deck','left',(232,126,430,135),(157,171,354,241)),
      ('sawcut','left',(289,558,302,600),(286,334,307,368)),
      ('timber side','right',(1106,610,1158,628),(142,353,234,374)),
      ('back','back',(1106,148,1621,171),(308,289,617,303)),
      ('core','left',(193,568,220,596),(168,333,193,359)),
      ('loop','entry',(171,118,186,120),(129,258,139,261))])

