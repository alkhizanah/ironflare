"""Paint the four Suburb shop charts at print resolution before baking the existing sheet."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

S = 4
FONTS = Path("/usr/share/fonts/noto-cjk")


def paint(sheet):
    paper, gold, vermilion = "#fff2cf", "#f6b956", "#b4402d"
    result = sheet.resize((256*S, 256*S), Image.Resampling.BICUBIC)
    d = ImageDraw.Draw(result)

    def text(x, y, label, size, color, style="SansCJK-Bold"):
        font = ImageFont.truetype(str(FONTS / ("Noto" + style + ".ttc")), size*S, index=0)
        d.text((x*S, y*S), label, font=font, fill=color, anchor="mm")

    def line(points, color=paper, width=1):
        d.line(tuple(i*S for i in points), color, round(width*S), joint="curve")

    def oval(box, color, outline=None, width=1):
        d.ellipse(tuple(i*S for i in box), color, outline, round(width*S))

    # The menu includes a hand-drawn bowl, scallions, egg, steam and a price.
    line((13,16,109,15,108,113,14,114,13,16), "#b5b59a", 1.25)
    text(61, 27, "らーめん", 19, paper)
    line((21,41,100,40), gold, 1.4)
    for x in (40,50,60):
        line((x,55,x+2,52,x-1,48,x+1,45), paper, 1.2)
    line((28,64,32,76,43,83,46,86,73,86,77,82,86,76,91,64), paper, 2)
    oval((27,55,92,72), "#663e29", paper, 2)
    for i in range(5):
        line((35+i*6,64,40+i*6,60,42+i*6,64,47+i*6,61),gold,1.6)
    oval((64,55,80,67),paper)
    oval((68,57,77,64),gold)
    for x,y in ((43,66),(47,63),(56,66),(41,60)):
        oval((x-2,y-2,x+2,y+2),"#97be74")
    line((59,61,94,44),paper,1.7)
    line((61,64,98,49),paper,1.7)
    text(61,97,"一杯  680円",14,gold)

    # Vertical projecting cedar board, inked on both faces.
    for x in (131,173):
        line((x,14,x,241),"#694327",1.25)
        for y in (17,237):
            oval((x-1.7,y-1.7,x+1.7,y+1.7),"#402e21")
    for i,glyph in enumerate("御食事処"):
        text(152,42+46*i,glyph,39,"#321e17","SerifCJK-Black")
    oval((140,204,165,230),vermilion)
    text(153,215,"味",18,paper)

    # Three indigo curtain panels. Keep the design off their slit edges.
    for x,glyph in zip((26,61,96),"うどん"):
        text(x,184,glyph,31,paper,"SerifCJK-Black")
    for y in (144,148,231,236):
        line((9,y,113,y),"#aac0cc",1)
    for x in range(16,114,18):
        for r in (4,7,9):
            d.arc(((x-r)*S,(222-r)*S,(x+r)*S,(222+r)*S),180,360,fill="#c0d0d5",width=S)

    # Reserve the bottom of the enamel chart for the front display facings.
    for i,glyph in enumerate("冷たい"):
        text(217,34+i*41,glyph,34,paper)
    line((192,157,206,145,219,145,232,151,245,143),paper,4)
    line((192,166,206,154,219,154,232,160,245,152),gold,2)
    d.rectangle((187*S,180*S,249*S,249*S),fill="#cbc7bb")
    for i in range(2):
        x = 188 + i*31
        d.rectangle((x*S,182*S,(x+28)*S,247*S),fill="#f7f6e9")
        for offset,color in ((1,"#918c87"),(4,"#b9b5aa"),(9,"#ffffff"),(24,"#d0cfc3"),(27,"#827a70")):
            line((x+offset,184,x+offset,246),color,2)
        for y in (186,241):
            line((x+1,y,x+27,y),"#58544f",2)
        line((x+2,210,x+26,199),"#806457",3)
        oval((x+4,208,x+24,230),"#8c4a30" if i else "#356c73")
        text(x+14,217,"茶" if i else "水",15,paper)
    sheet.paste(result.resize(sheet.size, Image.Resampling.LANCZOS))
