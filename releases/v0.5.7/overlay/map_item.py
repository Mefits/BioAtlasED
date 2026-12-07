"""One Qt scene item for the chart; no per-star QML objects or Tk dependency."""
import math
from PySide6.QtQuick import QQuickPaintedItem
from PySide6.QtCore import Qt,Signal,Slot,Property,QRectF,QPointF
from PySide6.QtGui import QColor,QPen,QImage,QFont
from bioatlas.core import Viewport,heat_color
from bioatlas.heat_render import HeatRaster
from bioatlas.ui_state import MAX_MAP_SPAN

class Chart(QQuickPaintedItem):
    picked=Signal(float,float,str)
    hovered=Signal(str)
    readout=Signal(str)
    def __init__(self,parent=None):
        super().__init__(parent);self.setAcceptedMouseButtons(Qt.LeftButton);self.setAcceptHoverEvents(True)
        self.view=Viewport();self.view.x=0;self.view.z=0;self.view.span=25000
        self.bins={};self.heat_max=0;self.stars=[];self.route=[];self.target='';self.player=None;self.selection=None;self.size=500;self.palette='sight';self.radius=1000;self.origin=dict(x=0,z=0);self.raster=HeatRaster();self.cached=None;self.drag=None;self.moved=False
        self.widthChanged.connect(self.invalidate);self.heightChanged.connect(self.invalidate)
    @Slot()
    def invalidate(self):self.cached=None;self.update()
    @Slot('QVariantMap')
    def configure(self,data):
        bins=data.get('bins',{})
        if bins is not self.bins:self.heat_max=max(bins.values(),default=0)
        self.bins=bins;self.stars=data.get('stars',[]);self.route=data.get('route',[]);self.target=data.get('target','');self.player=data.get('player');self.selection=data.get('selection');self.size=data.get('size',500);self.palette=data.get('palette','sight');self.radius=data.get('radius',1000);self.origin=data.get('origin',dict(x=0,z=0));self.russian=data.get('russian',True);self.invalidate()
    @Slot(float,float,float)
    def center(self,x,z,span):self.view.x=x;self.view.z=z;self.view.span=max(50,min(MAX_MAP_SPAN,span));self.view.constrain(max(1,self.width()),max(1,self.height()));self.invalidate()
    @Slot(float)
    def zoom(self,factor):self.view.span=max(50,min(MAX_MAP_SPAN,self.view.span*factor));self.view.constrain(max(1,self.width()),max(1,self.height()));self.invalidate()
    def point(self,x,z):
        s=self.view.scale(self.width(),self.height());return QPointF(self.width()/2+(x-self.view.x)*s,self.height()/2-(z-self.view.z)*s)
    def world(self,p):
        s=self.view.scale(self.width(),self.height());return self.view.x+(p.x()-self.width()/2)/s,self.view.z-(p.y()-self.height()/2)/s
    def paint(self,p):
        w,h=int(self.width()),int(self.height())
        if w<=0 or h<=0:return
        if self.cached is None:
            self.raster.prepare(self.bins,self.palette);self.cached=QImage.fromData(self.raster.render(self.view,w,h,self.size),'PPM')
        p.drawImage(0,0,self.cached);scale=self.view.scale(w,h)
        p.setRenderHint(p.RenderHint.Antialiasing)
        p.setPen(QPen(QColor('#556974'),1,Qt.DashLine))
        from bioatlas.atlas_scope import map_radii
        for r in ([self.radius] if isinstance(self.radius,(int,float)) and self.radius<1000 else map_radii(self.radius,self.origin)):
            c=self.point(self.origin['x'],self.origin['z']);rp=r*scale
            if rp<max(w,h)*3:
                p.drawEllipse(c,rp,rp)
                if rp<max(w,h):p.drawText(QPointF(c.x()+5,c.y()-rp+18),f'{r:,}'+(' св. лет' if self.russian else ' ly'))
        p.setPen(QPen(QColor('#0b1117'),1));p.setBrush(QColor('#edf2f4'))
        for star in self.stars:
            pt=self.point(star['x'],star['z'])
            if -3<=pt.x()<=w+3 and -3<=pt.y()<=h+3:p.drawEllipse(pt,1.7,1.7)
        if self.route:
            p.setPen(QPen(QColor('#adc2cc'),2))
            for a,b in zip(self.route,self.route[1:]):p.drawLine(self.point(a['x'],a['z']),self.point(b['x'],b['z']))
            for i,a in enumerate(self.route):
                pt=self.point(a['x'],a['z'])
                if a['name']==self.target:
                    p.setPen(QPen(QColor('#101419'),1));p.setBrush(QColor('#f5bc63'))
                    p.drawEllipse(pt,10,10)
                    p.setPen(QColor('#101419'));p.setFont(QFont('Consolas',9))
                    p.drawText(QRectF(pt.x()-10,pt.y()-10,20,20),Qt.AlignCenter,str(i+1))
                else:
                    p.setPen(QPen(QColor('#adc2cc'),1));p.setBrush(QColor('#202a2f'));p.drawEllipse(pt,3,3)
                    if len(self.route)<80:p.drawText(pt+QPointF(6,-5),str(i+1))
        if self.selection:
            pt=self.point(self.selection['x'],self.selection['z']);p.setPen(QPen(QColor('#f5bc63'),2));p.setBrush(Qt.NoBrush);p.drawEllipse(pt,13 if self.selection.get('name') and self.selection.get('name')==self.target else 9,13 if self.selection.get('name') and self.selection.get('name')==self.target else 9)
            for ax,ay in ((1,0),(-1,0),(0,1),(0,-1)):p.drawLine(pt+QPointF(ax*14,ay*14),pt+QPointF(ax*19,ay*19))
        p.setPen(QPen(QColor('#eed8a8'),1));p.setBrush(QColor('#ff4b55'))
        if self.player:
            pt=self.point(self.player['x'],self.player['z']);p.drawEllipse(pt,6,6)
            label=('Вы' if self.russian else 'You')+f" · Y {self.player.get('y',0):,.0f}"
            p.setFont(QFont('Consolas',10));fm=p.fontMetrics();label_width=fm.horizontalAdvance(label)+10
            label_y=max(4,pt.y()-32)
            positions=(pt.x()+10,pt.x()-label_width-10)
            active=next((a for a in self.route if a['name']==self.target),None)
            goal=self.point(active['x'],active['z']) if active else None
            rects=[QRectF(max(4,min(w-label_width-4,x)),label_y,label_width,24) for x in positions]
            rect=next((r for r in rects if goal is None or not r.adjusted(-12,-12,12,12).contains(goal)),rects[0])
            p.setBrush(QColor('#1b1417'));p.setPen(QPen(QColor('#9b5048'),1));p.drawRect(rect);p.setPen(QColor('#edf2f4'));p.drawText(rect,Qt.AlignCenter,label)
        p.setPen(QColor('#f5ba63'));sol=self.point(0,0);p.drawText(sol+QPointF(8,14),'Sol')
        p.setFont(QFont('Consolas',9));p.setPen(QColor('#a3afb6'));p.drawText(QPointF(12,22),'+Z ↑')
        nominal=110/max(scale,.000001);power=10**math.floor(math.log10(nominal));unit=max(v*power for v in (1,2,5) if v*power<=nominal)
        p.drawLine(QPointF(w-18-unit*scale,h-19),QPointF(w-18,h-19));p.drawText(QPointF(max(4,w-150),h-23),f'{unit:,.0f}'+(' св. лет' if self.russian else ' ly'))
        maximum=self.heat_max
        if maximum:
            for i in range(12):
                v=math.expm1(math.log1p(maximum)*(i+1)/12)
                p.fillRect(QRectF(12+i*9,h-30,9,5),QColor(heat_color(v,maximum,self.palette)))
            p.setPen(QColor('#a3afb6'))
            p.drawText(QPointF(12,h-12),('Кандидатов в ячейке: ' if self.russian else 'Candidates per cell: ')+f'1–{maximum}' if maximum>1 else ('1 кандидат в ячейке' if self.russian else '1 candidate per cell'))

    def mousePressEvent(self,e):self.drag=(e.position(),self.view.x,self.view.z);self.moved=False;e.accept()
    def mouseMoveEvent(self,e):
        if self.drag:
            start,x,z=self.drag;d=e.position()-start;self.moved=self.moved or abs(d.x())+abs(d.y())>5;s=self.view.scale(self.width(),self.height());self.view.x=x-d.x()/s;self.view.z=z+d.y()/s;self.view.constrain(max(1,self.width()),max(1,self.height()));self.invalidate()
        e.accept()
    def nearest(self,p):
        best=None;limit=100
        for star in self.stars:
            pt=self.point(star['x'],star['z']);d=(pt.x()-p.x())**2+(pt.y()-p.y())**2
            if d<limit:limit=d;best=star
        return best
    def mouseReleaseEvent(self,e):
        if self.drag and not self.moved:
            star=self.nearest(e.position());x,z=self.world(e.position());self.picked.emit(star['x'] if star else x,star['z'] if star else z,star['name'] if star else '')
        self.drag=None;e.accept()
    def hoverMoveEvent(self,e):
        star=self.nearest(e.position());self.hovered.emit(star['name'] if star else '');x,z=self.world(e.position());self.readout.emit(f'X {x:,.0f} · Z {z:,.0f}')
    def hoverLeaveEvent(self,e):self.hovered.emit('')
    def wheelEvent(self,e):self.zoom(.8 if e.angleDelta().y()>0 else 1.25);e.accept()
