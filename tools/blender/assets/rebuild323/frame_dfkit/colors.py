"""Corresponding study and studio swatches of the structural steel."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'formwork_dfkit'))
from colors import compare
if __name__=='__main__':
    compare('057',[('outer column','entry',(37,326,44,412),(50,417,57,485)),
       ('inner column','entry',(320,212,326,270),(327,293,334,346)),
       ('beam web','entry',(336,193,439,198),(354,275,444,279)),
       ('upper sheet','entry',(222,105,312,143),(339,177,466,199)),
       ('top rail','entry',(205,147,317,150),(341,231,454,234)),
       ('pad','entry',(26,435,55,440),(45,507,61,511))])
