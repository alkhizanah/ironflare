"""Concrete spigot, socket, through bores, barrel side and pine."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'formwork_dfkit'))
from colors import compare
if __name__=='__main__':
    compare('069',[('spigot','entry',(156,221,193,231),(375,346,424,355)),
      ('edge','entry',(146,423,193,433),(168,528,191,534)),
      ('mouth','entry',(103,310,121,355),(100,410,110,455)),
      ('deep bore','entry',(137,297,177,346),(145,448,191,496)),
      ('socket','back',(1183,223,1221,229),(379,337,418,348)),
      ('sleeper','entry',(206,450,266,469),(260,541,348,554)),
      ('chock','entry',(65,419,83,438),(67,518,88,530)),
      ('barrel','left',(255,571,333,610),(307,128,398,159)),
      ('lower','left',(307,797,402,864),(299,411,387,475)),
      ('shadow','left',(303,902,408,924),(289,514,389,534)),
      ('end','left',(196,953,231,976),(238,584,266,599))])
