import sys
from PIL import Image
pre, out = sys.argv[1], sys.argv[2]
ims=[Image.open('%s_%d.png'%(pre,i)).convert('RGB') for i in range(8)]
w,h=ims[0].size; s=300/w
o=Image.new('RGB',(int(w*s)*8,int(h*s)))
for i,im in enumerate(ims): o.paste(im.resize((int(w*s),int(h*s))),(i*int(w*s),0))
o.save(out)
