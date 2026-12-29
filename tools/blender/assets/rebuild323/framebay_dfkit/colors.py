"""Compare matching steel, decking and footing patches in the two images."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'formwork_dfkit'))
from colors import compare
if __name__=='__main__':
    compare('058',[('column','entry',(81,251,103,429),(127,289,146,523)),
       ('beam web','entry',(209,132,425,148),(188,182,454,201)),
       ('deck','entry',(165,43,364,105),(212,64,413,146)),
       ('pad','entry',(60,505,121,516),(115,596,154,602)),
       ('head plate','entry',(80,129,96,164),(126,179,143,210))])
