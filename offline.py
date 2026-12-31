import os, time, re, json, glob, datetime, ctypes
from PyQt5.QtCore import QTimer,Qt
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QCursor

class Input(ctypes.Structure):
    _fields_=[("size",ctypes.c_uint),("tick",ctypes.c_uint)]
def idle():
    info=Input(8,0)
    if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return ((ctypes.windll.kernel32.GetTickCount()-info.tick)&0xffffffff)/1000
    return 0

labels={'task_started':'开始','task_complete':'完成','turn_aborted':'中断'}
event=re.compile(rb'^\{"timestamp":"([^"]{1,42})".{0,100}?"type":"event_msg","payload":\{"type":"(task_started|task_complete|turn_aborted)"')
class Watch:
    def __init__(self,folder,root=None):
        self.folder=folder
        self.root=root or os.path.join(os.environ.get('CODEX_HOME',r'D:\app\Codex\home'),'sessions')
        self.file=os.path.join(folder,'Codex状态.json')
        self.offset={}
        self.active={}
        self.history=[]
        self.discover=0
        self.paths=[]
        self.since=time.time()
        self.online=False
        try:
            with open(self.file,encoding='utf8') as f:
                self.history=json.load(f)['最近事件'][-100:]
        except (OSError,ValueError,KeyError,TypeError):pass
    def status(self):
        if not self.online:return '未检测到本地记录'
        if self.active:return '处理中 · %d 个任务'%len(self.active)
        if self.history:return '最近'+self.history[-1]['状态']+' · '+self.history[-1]['时间'][11:16]
        return '等待任务'
    def save(self):
        data={'状态':self.status(),'最近事件':self.history}
        try:
            with open(self.file+'.tmp','w',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
            os.replace(self.file+'.tmp',self.file)
        except OSError:pass
    def poll(self):
        before=self.status()
        now=time.time()
        if now>=self.discover:
            self.paths=glob.glob(os.path.join(self.root,'*','*','*','rollout-*.jsonl'))
            self.online=bool(self.paths)
            self.discover=now+8
        changes=[]
        for path in self.paths:
            try:
                st=os.stat(path)
                start=self.offset.get(path)
                if start==st.st_size:continue
                if start is None and st.st_mtime<self.since-7200:
                    self.offset[path]=st.st_size;continue
                if start is None or start>st.st_size:start=max(0,st.st_size-2097152)
                with open(path,'rb') as fp:
                    fp.seek(start)
                    while fp.tell()<st.st_size:
                        pos=fp.tell()
                        prefix=fp.readline(224)
                        chunk=prefix
                        while chunk and not chunk.endswith(b'\n'):chunk=fp.readline(8192)
                        if not chunk:fp.seek(pos);break
                        m=event.match(prefix)
                        if not m:continue
                        stamp=datetime.datetime.fromisoformat(m[1].decode().replace('Z','+00:00')).timestamp()
                        changes.append((stamp,path,m[2].decode()))
                    self.offset[path]=fp.tell()
            except (OSError,ValueError,OverflowError):continue
        latest=None
        for stamp,path,typ in sorted(changes):
            if typ=='task_started':self.active[path]=stamp
            else:self.active.pop(path,None)
            if stamp<self.since:continue
            self.history.append({'时间':time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(stamp)),'状态':labels[typ]})
            self.history=self.history[-100:]
            latest=typ
        for path in list(self.active):
            try:
                if now-os.path.getmtime(path)>7200:self.active.pop(path)
            except OSError:self.active.pop(path)
        if latest or self.status()!=before:self.save()
        return latest

class Offline:
    def init_offline(self,folder,w,h):
        self.logical=(w,h)
        self.scale_pct=int(self.state.get('scale_pct',100))
        self.resize_pet(self.scale_pct,False)
        self.follow=self.state.get('link_codex',True)
        self.watch=Watch(folder) if self.follow else None
        self.pending_status=None
        self.first_poll=True
        self.offline_timer=QTimer(self)
        self.offline_timer.timeout.connect(self.offline_tick)
        self.offline_timer.start(2000)
        self.silent_seconds=0
    def resize_pet(self,pct,save=True):
        if pct not in (45,60,75,90,100,115,130):pct=100
        self.scale_pct=pct
        self.roam_anim=None
        x=self.x()+self.width()//2
        y=self.y()+self.height()
        screen=self.screen() or QApplication.primaryScreen()
        geo=screen.availableGeometry()
        self.setFixedSize(*(round(v*pct/100) for v in self.logical))
        self.move(max(geo.left(),min(x-self.width()//2,geo.right()+1-self.width())),max(geo.top(),min(y-self.height(),geo.bottom()+1-self.height())))
        if hasattr(self,'refresh_bubble_layout'):self.refresh_bubble_layout()
        if save:self.state.set('scale_pct',pct)
        self.update()
    def link(self,on):
        self.follow=bool(on)
        self.state.set('link_codex',self.follow)
        self.pending_status=None
        self.first_poll=True
        if not on and self.watch:
            self.watch.active.clear()
            self.watch.online=False
        self.watch=Watch(os.path.dirname(self.state.path)) if on else None
        self.say('本地联动已开启。' if on else '已暂停状态记录。')
    def offline_menu(self,menu):
        size=menu.addMenu('体型大小  ·  %d%%'%self.scale_pct)
        for i in (45,60,75,90,100,115,130):
            a=size.addAction(str(i)+'%'+('   原始大小' if i==100 else ''))
            a.setCheckable(True);a.setChecked(self.scale_pct==i)
            a.triggered.connect(lambda checked,k=i:self.resize_pet(k))
        sub=menu.addMenu('Codex  ·  '+(self.watch.status() if self.watch else '已关闭'))
        a=sub.addAction('本地记录与提醒')
        a.setCheckable(True);a.setChecked(self.follow);a.triggered.connect(self.link)
        if self.watch:
            sub.addSeparator()
            for r in self.watch.history[-6:][::-1]:
                sub.addAction(r['时间'][5:]+'   '+r['状态']).setEnabled(False)
    def offline_tick(self):
        now=time.time()
        away=idle()
        if self.dozing and away<3:
            self.dozing=False
            self.last_user_time=now
            self.auto_yawn_done=False
            if self.mood=='sleepy': self.set_mood('calm',None)
        if self.watch:
            typ=self.watch.poll()
            if self.first_poll:
                self.first_poll=False
                self.watch.save()
            if typ:self.pending_status=(typ,now)
            # 任务进行中认真站岗，任务结束后回平静
            if self.watch.active and not self.dozing:
                if self.mood!='focus': self.set_mood('focus',None)
            elif self.mood=='focus' and not self.watch.active:
                self.set_mood('calm',None)
        if self.quiet or self.focus_until>now or not self.chatter:
            self.pending_status=None;return
        if self.pending_status:
            typ,when=self.pending_status
            if now-when>25:self.pending_status=None;return
            if self.dragging or self.bubble_until>now or self.action_active or self.dozing or self.skin_loading:return
            self.pending_status=None
            text={'task_started':'任务开始','task_complete':'任务完成','turn_aborted':'任务中断'}[typ]
            self.next_chatter_time=now+35
            if typ=='task_started':
                self.set_mood('focus',None)
                self.start_action('nod',bubble=text,user=False,auto=True)
            elif typ=='task_complete':
                self.set_mood('happy',120)
                self.start_action('spin',bubble=text,user=False,auto=True)
                self.spawn_burst()
            else:
                self.set_mood('curious',90)
                self.start_action('peek',bubble=text,user=False,auto=True)
    def minute(self,now):
        if not self.auto_dress or now<self.next_dress_time:return
        if self.quiet or self.dragging or self.focus_until>now or self.skin_loading or self.action_active:return
        was=self.dozing
        self.next_dress_time=now+60
        self.set_skin((self.skin_idx+1)%self.outfit_count,by_auto=True)
        self.dozing=was

