"""White Windows receiver with a DPI-scaled illustration and native text."""
import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

W, H = 704, 466
INK, BODY, MUTED = "#132E35", "#354F59", "#5D737B"
TEAL, DEEP, LIGHT = "#008674", "#006C5D", "#E3F7F1"
EDGE, PAPER = "#DBE6E7", "#FFFFFF"
FONT = "Microsoft YaHei UI"


class Art:
    """Draw at high resolution, then downsample only the non-QR artwork."""
    def __init__(self, w, h, bg=PAPER):
        self.image = Image.new("RGBA", (w*3, h*3), bg)
        self.d = ImageDraw.Draw(self.image)

    def box(self, bounds, radius, fill, stroke=None, width=1):
        self.d.rounded_rectangle([round(v*3) for v in bounds], radius*3,
                                 fill=fill, outline=stroke, width=round(width*3))

    def dot(self, x, y, r, color):
        self.d.ellipse([(x-r)*3, (y-r)*3, (x+r)*3, (y+r)*3], fill=color)

    def line(self, points, color, width=2):
        self.d.line([(x*3,y*3) for x,y in points], fill=color,
                    width=round(3*width), joint="curve")
        for x,y in (points[0], points[-1]):
            self.dot(x,y,width/2,color)

    def wave(self, cx, cy, spacing, heights, color, width):
        for i, h in enumerate(heights):
            x = cx + (i - (len(heights)-1)/2)*spacing
            self.line([(x,cy-h/2),(x,cy+h/2)], color, width)

    def logo(self, x, y):
        self.box((x,y,x+38,y+38), 12, TEAL)
        self.wave(x+19, y+19, 5, [4,13,21,10,5], PAPER, 2.7)

    def resize(self, size):
        return self.image.resize(size, Image.Resampling.LANCZOS)


def logo(size):
    icon = Art(40,40,(0,0,0,0))
    icon.logo(1,1)
    return icon.resize((size,size))


def devices(a):
    # Soft concentric rings, desktop, phone, and a shared confirmation mark.
    for r, color in [(123,"#E0F5EF"), (100,"#D1EFE7"), (77,"#BFEAE0")]:
        a.dot(180,228,r,color)
    for x,y,r in [(84,159,3),(273,295,3),(248,130,2),(117,322,2)]:
        a.dot(x,y,r,"#58BCA9")
    a.box((160,260,194,286),5,"#649C97")
    a.box((140,283,214,290),3,"#23565B")
    a.box((90,167,264,270),12,"#18464D")
    a.box((96,173,258,257),7,"#FAFFFF")
    a.wave(171,214,8,[4,12,22,11,33,49,22,34,17,9,20,8,4],TEAL,4)
    a.dot(177,263,1.6,"#A3E8D7")
    a.box((221,212,276,305),10,PAPER)
    a.box((224,215,273,302),8,"#123D45")
    a.box((228,219,269,298),5,"#F2FFFC")
    a.line([(243,222),(254,222)],"#123D45",3)
    a.wave(248,259,5,[6,13,24,10,4],TEAL,2.7)
    a.line([(242,294),(255,294)],"#326766",1.5)
    a.dot(249,168,25,PAPER)
    a.dot(249,168,22,TEAL)
    a.line([(239,168),(246,175),(260,160)],PAPER,4)


def compose(scale, paired, auto, hover, focus, send=False):
    a = Art(W,H)
    a.logo(28,18)
    a.line([(28,74),(676,74)],EDGE,1)
    a.box((28,94,332,382),21,"#EDF8F6")
    if paired:
        devices(a)
    else:
        # Keep the entire quiet zone white.
        a.box((52,114,308,370),18,"#DCEFED")
        a.box((52,110,308,366),18,PAPER,"#D6EAE6")
        for x,dx in [(65,1),(295,-1)]:
            for y,dy in [(123,1),(353,-1)]:
                a.line([(x+15*dx,y),(x,y),(x,y+dy*15)],TEAL,2.5)
    a.box((529,22,629,53),15,LIGHT if paired else "#F0F4F6")
    a.dot(548,37.5,4,TEAL if paired else "#7C8E99")
    if hover == "more":
        a.box((640,20,676,55),9,"#EDF5F4")
    for x in [651,658,665]:
        a.dot(x,37.5,1.8,BODY)
    a.box((364,204,676,248),10,"#F7FAFA" if hover!="ip" else "#EFF8F6",EDGE)
    a.box((380,218,396,229),2,None,MUTED,1.5)
    a.line([(388,229),(388,233)],MUTED,1.5)
    a.line([(383,233),(393,233)],MUTED,1.5)
    a.line([(647,224),(652,229),(657,224)],MUTED,1.6)
    for key, x, enabled in [("auto",471,auto), ("send",631,send)]:
        a.box((x,263,x+44,287),12,(DEEP if hover==key else TEAL) if enabled
              else ("#91A7AF" if hover==key else "#B4C4CA"))
        a.dot(x+(32 if enabled else 12),275,9,PAPER)
    a.box((364,327,516,371),11,DEEP if hover=="refresh" else TEAL)
    a.box((528,327,676,371),11,"#EEF8F6" if hover=="help" else PAPER,"#C8DADB")
    a.d.arc((383*3,341*3,399*3,357*3),-45,263,fill=PAPER,width=5)
    a.line([(398,340),(398,345),(393,345)],PAPER,1.7)
    a.line([(394,341),(398,345)],PAPER,1.7)
    for r in [5,10]:
        a.d.arc(((553-r)*3,(356-r)*3,(553+r)*3,(356+r)*3),218,322,fill=BODY,width=5)
    a.dot(553,356,1.8,BODY)
    a.line([(28,402),(676,402)],EDGE,1)
    a.line([(30,426),(38,423),(46,426),(45,435),(38,441),(31,435),(30,426)],TEAL,1.6)
    a.line([(35,432),(37,434),(41,430)],TEAL,1.6)
    if focus:
        x,y,r,b = TARGETS[focus]
        a.box((x-3,y-3,r+3,b+3),12,None,"#148AEE",2)
    return a.resize((round(W*scale),round(H*scale)))


TARGETS = {"ip":(364,204,676,248), "auto":(364,259,516,312), "send":(528,259,676,312),
           "refresh":(364,327,516,371), "help":(528,327,676,371),
           "more":(640,20,676,55)}


class Window:
    def __init__(self, root, ips, make_qr, reload_ips, paste, hotspot, revoke, send):
        self.root, self.ips, self.make_qr = root, ips, make_qr
        self.reload_ips, self.paste = reload_ips, paste
        self.address = tk.StringVar(value=ips[0])
        self.send = send
        self.actions = {"ip":self.pick, "auto":self.toggle, "send":self.toggle_send, "refresh":self.refresh,
                        "help":hotspot, "more":self.more}
        self.revoke = revoke
        self.hover = self.focus = self.down = self.phone = None
        self.note, self.error = "", False
        root.configure(bg=PAPER)
        root.resizable(False,False)
        self.scale = min(max(1,root.winfo_fpixels("1i")/96),
                         (root.winfo_screenheight()-100)/H, (root.winfo_screenwidth()-20)/W)
        self.canvas = tk.Canvas(root,width=self.p(W),height=self.p(H),bg=PAPER,
                                highlightthickness=0, takefocus=True)
        self.canvas.pack()
        self.icon = ImageTk.PhotoImage(logo(64))
        root.iconphoto(True,self.icon)
        self.canvas.bind("<Motion>",self.motion)
        self.canvas.bind("<Leave>",lambda _:self.highlight(None))
        self.canvas.bind("<ButtonPress-1>",self.press)
        self.canvas.bind("<ButtonRelease-1>",self.release)
        root.bind("<Tab>",self.tab)
        root.bind("<Return>",self.activate)
        root.bind("<space>",self.activate)
        root.bind("<Escape>",lambda _:self.highlight(None))
        self.canvas.focus_set()
        self.new_code()

    def p(self,n):
        return round(n*self.scale)

    def text(self,x,y,value,size=14,color=BODY,bold=False,anchor="w",face=FONT):
        self.canvas.create_text(self.p(x),self.p(y),text=value,fill=color,anchor=anchor,
                  font=(face,-self.p(size),"bold" if bold else "normal"))

    def paint(self):
        self.canvas.delete("all")
        self.background = ImageTk.PhotoImage(compose(self.scale, self.phone,
                    self.paste.is_set(), self.hover, self.focus, self.send.is_set()))
        self.canvas.create_image(0,0,image=self.background,anchor="nw")
        t = self.text
        t(78,36,"语音输入",19,INK,True)
        t(168,38,"Voice Input",14,MUTED,face="Segoe UI")
        t(589,37,"已配对" if self.phone else "等待配对",13,DEEP if self.phone else BODY,anchor="center")
        if self.phone:
            t(364,121,"已配对成功",25,INK,True)
            t(364,162,"手机   "+self.phone,15,DEEP,True)
            t(364,185,"可以最小化窗口，继续接收文字。",14,MUTED)
        else:
            self.canvas.create_image(self.p(180),self.p(238),image=self.qr)
            t(364,121,"扫码连接电脑",25,INK,True)
            t(364,162,"在手机端打开「语音输入」，点击扫码配对。",14,MUTED)
            t(364,185,"支持同一局域网或手机热点。",14,MUTED)
        t(409,226,"本机 IP",13,MUTED)
        t(474,226,self.address.get(),15,INK,True,face="Segoe UI")
        t(364,275,"自动粘贴",16,INK,True)
        t(364,302,"粘贴到当前光标处" if self.paste.is_set() else "仅复制到剪贴板",13,MUTED)
        t(528,275,"自动发送",16,INK,True)
        t(528,302,"粘贴后按 Enter",13,DEEP if self.send.is_set() else MUTED)
        t(454,349,"显示二维码" if self.phone else "刷新二维码",14,PAPER,True,"center")
        t(615,349,"热点连接助手",14,BODY,False,"center")
        t(55,432,"加密传输",13,DEEP)
        t(676,432,self.note or "请勿分享配对二维码",13,"#B43E28" if self.error else MUTED,anchor="e")

    def new_code(self):
        self.phone = None
        self.note, self.error = "",False
        order = [self.address.get(),*(ip for ip in self.ips if ip != self.address.get())]
        self.qr = ImageTk.PhotoImage(self.make_qr(order,self.p(248)))
        self.paint()

    def refresh(self):
        ips = self.reload_ips()
        if not ips:
            self.notify("未连接网络，请先连接手机热点或 Wi-Fi",True)
            return
        self.ips = ips
        self.address.set(ips[0])
        self.new_code()

    def notify(self,note,error=False,phone=None):
        if phone and not self.phone:
            self.root.bell()
        if phone:
            self.phone = phone
        self.note,self.error = note,error
        self.paint()

    def toggle(self):
        if self.paste.is_set():
            self.send.clear()
            self.paste.clear()
        else:
            self.paste.set()
        self.paint()

    def toggle_send(self):
        if self.send.is_set():
            self.send.clear()
        else:
            self.paste.set()
            self.send.set()
        self.paint()

    def popup(self,menu,x,y):
        try:
            menu.tk_popup(self.canvas.winfo_rootx()+self.p(x),self.canvas.winfo_rooty()+self.p(y))
        finally:
            menu.grab_release()

    def pick(self):
        menu = tk.Menu(self.root,tearoff=False,font=(FONT,10))
        for ip in self.ips:
            menu.add_radiobutton(label=ip,variable=self.address,value=ip,command=self.new_code)
        self.popup(menu,364,249)

    def more(self):
        menu = tk.Menu(self.root,tearoff=False,font=(FONT,10))
        menu.add_command(label="取消所有配对并退出",command=self.revoke)
        self.popup(menu,516,56)

    def hit(self,event):
        for key,(x,y,r,b) in TARGETS.items():
            if self.p(x)<=event.x<=self.p(r) and self.p(y)<=event.y<=self.p(b):
                return key

    def highlight(self,key):
        if self.hover != key or self.focus:
            self.hover,self.focus = key,None
            self.canvas.config(cursor="hand2" if key else "")
            self.paint()

    def motion(self,event):
        self.highlight(self.hit(event))

    def press(self,event):
        self.down = self.hit(event)

    def release(self,event):
        key,self.down = self.down,None
        if key and key == self.hit(event):
            self.actions[key]()

    def tab(self,event):
        keys = list(TARGETS)
        step = -1 if event.state & 1 else 1
        index = keys.index(self.focus) if self.focus else (-1 if step==1 else 0)
        self.focus = keys[(index+step)%len(keys)]
        self.paint()
        return "break"

    def activate(self,event):
        if self.focus:
            self.actions[self.focus]()
        return "break"


def write_icon(path):
    """Windows DIBs at small sizes, lossless PNG at 256 pixels."""
    import io
    import struct
    sizes = (16,20,24,32,40,48,64,96,128,256)
    directory = bytearray(struct.pack("<HHH",0,1,len(sizes)))
    offset = len(directory) + 16*len(sizes)
    frames = bytearray()
    for n in sizes:
        image = logo(n)
        if n == 256:
            stream = io.BytesIO()
            image.save(stream, "PNG")
            frame = stream.getvalue()
        else:
            # DIB icons store the bottom-up color plane followed by a 1-bit AND mask.
            pixels = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            color = pixels.tobytes("raw","BGRA")
            stride = ((n+31)//32)*4
            mask = bytearray(n*stride)
            for i, alpha in enumerate(color[3::4]):
                if not alpha:
                    y,x = divmod(i,n)
                    mask[y*stride+x//8] |= 128 >> (x%8)
            frame = struct.pack("<IiiHHIIiiII",40,n,n*2,1,32,0,len(color),0,0,0,0) + color + mask
        directory.extend(struct.pack("<BBBBHHII",n%256,n%256,0,0,1,32,len(frame),offset))
        frames.extend(frame)
        offset += len(frame)
    with open(path,"wb") as output:
        output.write(directory+frames)


if __name__ == "__main__":
    write_icon("voice.ico")
