"""Atlas dimensions measured from the lower left."""
SIZE=2048
TIMBER=('pine','cedar','larch','smoke','batten')
CHART={t:(0,144*i,1536,144) for i,t in enumerate(TIMBER)}
CHART.update(glass=(1536,0,512,720),wall=(0,720,976,720),roof=(976,720,1072,720),
             floor=(0,1440,640,608),plate=(640,1440,272,336),bolt=(912,1440,272,336),
             end=(640,1776,272,272),stone=(912,1776,272,272),iron=(1184,1440,864,108),
             rail=(1184,1764,432,96),girt=(1184,1664,864,100),fascia=(1184,1548,864,116),snow=(1184,1860,432,188),
             door=(1616,1764,184,284),latch=(1800,1764,248,284))
