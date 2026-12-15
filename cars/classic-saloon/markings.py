"""Rebuild the local decal atlas with Pillow and DejaVu Sans."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ink, cream, red = '#13181c', '#ffeccb', '#981221'
im = Image.new('RGB',(1024,512),ink)
draw = ImageDraw.Draw(im)
def label(x,y,txt,size,colour=cream):
    draw.text((x,y),txt,fill=colour,font=ImageFont.truetype('DejaVuSans-Bold.ttf',size),anchor='mm')

# Horizontal speedometer, totalizer, fuel and temperature readouts.
for k in range(33):
    x=62+28*k
    draw.line((x,96,x,63 if k%4==0 else 81),cream,4)
    if k%4==0:
        label(x,36,str(k*5),32)
draw.rectangle((50,101,970,116),'#373d3d')
draw.rectangle((50,101,68,116),'#ee4f25')
label(512,138,'km/h',20)
for i,n in enumerate('046321'):
    x=412+40*i
    draw.rectangle((x-18,164,x+18,211),'#cebfaa' if i==5 else '#333635')
    label(x,186,n,32,ink if i==5 else cream)
for x,txt in [(174,'0    1/2    1'),(850,'50   90   130')]:
    label(x,147,txt,21)
    for dx in range(-60,61,12):
        draw.line((x+dx,166,x+dx,177),cream,3)
    draw.line((x+12,208,x-20,165),'#fd7333',5)
for x,col in [(303,'#a32316'),(345,'#bb852e'),(680,'#288872'),(722,'#1c6892')]:
    draw.ellipse((x-12,175,x+12,199),col)
# Plain enamel badge, rear lettering, radio scale and shift pattern.
draw.rectangle((0,256,255,511),red)
for x in range(10,255,9):
    draw.line((x,256,x,511),'#6b1115',3)
label(510,297,'S A L O O N',49)
for x in range(276,753,9):
    draw.line((x,411,x,428 if (x-276)%45 else 440),cream,2)
label(512,384,'88   90   92   96   100   104   108',23)
label(512,470,'M H z',20)
draw.line((472,372,472,483),'#fc4e29',4)
label(896,314,'1   3   R',38)
label(870,452,'2   4',38)
draw.line((820,347,820,420),cream,6)
draw.line((897,347,897,420),cream,6)
draw.line((820,382,967,382,967,347),cream,6)
im.save(Path(__file__).with_name('markings.png'))
