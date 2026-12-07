"""Qt application orchestration. All domain logic comes from BioAtlas, not Tk."""
import copy,csv,json,math,os,queue,time,sqlite3,threading
from datetime import datetime,timezone
from pathlib import Path
from PySide6.QtCore import QObject,Property,Signal,Slot,QTimer,QUrl
from PySide6.QtGui import QGuiApplication,QDesktopServices,QKeySequence
from shortcuts import DEFAULTS,restored,changed as change_binding
from PySide6.QtWidgets import QFileDialog
from controller import Bridge,Rows
from bioatlas.storage import Store
from bioatlas.services import LiveService
from bioatlas.journal import Journal
from bioatlas.core import SPECIES,ALL_SPECIES,filter_systems,cells,plan_route
from bioatlas.atlas_heat import AtlasHeat,download_heat
from bioatlas.atlas_scope import numeric_radius,scope_value,full_radius
from bioatlas.data import load_region
from bioatlas.jobs import Jobs
from bioatlas.details_model import system_view,short_body,same_system,physical_line
from bioatlas.navigation import navigation_view,ship_planets,nearby_planet,scene,planet_checks
from bioatlas.sampling import sampling_view
from bioatlas.hud_content import SpaceFacts,sample_text
from bioatlas.origins import SOL,COLONIA
from bioatlas.bio_catalog import EXTRA_CHOICES
from bioatlas.i18n import set_language,tr
from bioatlas.inventory import import_journals
from bioatlas import travel
from bioatlas.preparation_data import sources,AUTO_FIELDS,field_text
from bioatlas.carrier_context import CarrierMenu,carrier_overview

from bioatlas import __version__ as VERSION
DEFAULT_PREP=dict(source='',destination='',via='',services='0',cargo='0',stock='0',tank='1000',reserve='100',price='0',minutes='20',carrierID='',range='90',efficiency='60',boost='4')

class FullBridge(QObject):
    changed=Signal()
    serviceMessage=Signal(str,object)
    chartChanged=Signal()
    focusChart=Signal(float,float,float)
    hudChanged=Signal()
    def __init__(self,start_live=True,profile=None):
        super().__init__();self.closed=False
        self.tree=Rows();self.stock=Rows();self.state={};self.query='';self.equipment='ship';self.region='all';self.owned=False;self._detail='';self._error='';self._tab='map'
        self.profile=Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))/'BioAtlas-Python'/'atlas.sqlite'
        self._locale='ru';self._scale=100;default=Path.home()/'Saved Games'/'Frontier Developments'/'Elite Dangerous';self._directory=str(default.resolve()) if default.is_dir() else ''
        # The full release uses the established format/profile; the small preview
        # remains read-only. Backup before the first full Qt launch.
        path=Path(profile) if profile else self.profile
        self.store=Store(path)
        if not self.store.get('qtFullMigration',False):
            if path.stat().st_size>0:self.store.backup(path.with_name('atlas-before-qt.sqlite'))
            self.store.put('qtFullMigration',True)
        self._locale=self.store.get('language',self._locale);set_language(self._locale)
        self._scale=int(self.store.get('uiScale',self._scale));self._scale=max(50,min(150,self._scale))
        self._directory=self.store.get('journalDir',self._directory);self._tab='map'
        self.jobs=Jobs();self.journal=Journal();self.position=None;self.nav=None;self.visited=set();self.skipped=set(self.store.progress()[2]);self.pending=None
        saved_route=self.store.route() or {}
        self.heat=AtlasHeat(self.store);self.raw=[];self.filtered=[];self.route=saved_route.get('route',saved_route);self.selected=None;self.pending=saved_route.get('navigationTarget')
        from bioatlas.catalogue_http import configure_workers
        configure_workers(3)
        settings=self.store.get('settings',{});bits=dict(t=1,water=6,sulphur=24,discus=32,clypeus=192,cucumisis=256,extremus=512,segmentatus=1024,biconcavis=2048)
        legacy_mask=sum(bit for key,bit in bits.items() if settings.get(key,key in ('t','water')))
        self.min_planets=max(1,min(4,int(self.store.get('minCandidatePlanets',1))))
        self.mask=int(self.store.get('qtTargetMask',1|8|1024|2048))&ALL_SPECIES;self.grid=int(settings.get('grids',{}).get('atlas',500));self.palette=self.store.get('mapPalette','sight');self.center=dict(self.store.get('center',dict(x=0,y=0,z=0)))
        self.origin_name=self.store.get('heatSource','Sol');self.origin_name='Корабль' if self.origin_name=='Меня' else self.origin_name
        self.origin=dict(self.store.get('heatOriginSnapshot') or SOL) if self.origin_name=='Корабль' else dict(COLONIA if self.origin_name=='Colonia' else SOL)
        self.radius=self.store.get('heatDownloadRadius',1000);self.exp_radius=int(settings.get('radius',250));self.jump=str(self.store.get('jump',settings.get('jump','90')));self.limit=int(settings.get('limit',25));self.extra=self.store.get('extraBio','Только цели');self.extra=self.extra if self.extra in EXTRA_CHOICES else 'Только цели'
        self.bounds=[float(settings.get(k,v)) for k,v in zip(('dmin','dmax','ymin','ymax'),(0,100000,-6000,6000))];self._bins={};self._chart={};self._summary={};self._hud={};self._progress=dict(text='',percent=-1,elapsed='00:00',busy=False);self.started=0;self.busy_channel='';self.load_origin=None;self.load_radius=None;self._cache_status='';self._atlas_tiles_ready=0
        self.planets=Rows();self.stops=Rows();self.inventory_rows=Rows();self.travel_rows=Rows();self.inventory_data={};self.inv_tab='ready'
        self.travel_plans=self.store.get('travelRoutes',{});self.travel_active=self.store.get('travelActive','expedition');self.prep_kind='carrier';self.prep_owner=self.store.get('prepOwner','')
        self.prep_settings={k:dict(DEFAULT_PREP,**self.store.get('prepSettings:'+k,{})) for k in ('carrier','neutron')};self.prep_auto={k:{f:self.store.get('prepAuto:'+k,{}).get(f,True) for f in fields} for k,fields in AUTO_FIELDS.items()}
        self.hud_enabled=bool(self.store.get('overlayEnabled',False));self.hud_scale=int(self.store.get('overlayScale',100));self.hud_alpha=int(self.store.get('overlayAlpha',93));self.hud_mode=self.store.get('overlayMode','Авто');self.hotkey_bindings=restored(self.store.get('overlayHotkeys'),self.store.get('overlayNextKey','F11'));self.hud_next=self.hotkey_bindings['next'];self.sound=bool(self.store.get('readySound',False));self._was_ready=False;self.hud_collapsed=bool(self.store.get('overlayCollapsed',False));self.hud_locked=True;self.hud_manual_hidden=False;self.copy_notice='';self.copy_timer=QTimer(self);self.copy_timer.setSingleShot(True);self.copy_timer.setInterval(5000);self.copy_timer.timeout.connect(self.clear_copy_notice);self._game=False;self._keys={};self._hud_window=None;self._control_window=None;self._foreground_cache=(0,'');self.carrier_menu=CarrierMenu();self.facts=SpaceFacts(self.store)
        self.delivery='';self._inventory_owner=None;self._last_system=None;self.serviceMessage.connect(self.on_event)
        self.live=LiveService(self.store,lambda k,v:self.serviceMessage.emit(k,v)) if start_live else None
        if self.live:self.live.set_directory(self._directory)
        self.chart=None;self.chart_views={};self.chartChanged.connect(self.update_chart);self.keys=None
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(100)
        self.clock=QTimer(self);self.clock.timeout.connect(self.tick);self.clock.start(500)
        self.sync_preparation();self.refresh();self.rebuild();self.refresh_inventory();self.recompute_heat();self.refresh_travel();self.refresh_hud()
        scope=saved_route.get('scope')
        if isinstance(scope,(list,tuple)) and len(scope)==3:
            self.load_origin=dict(x=scope[0],y=0,z=scope[1]);self.load_radius=scope[2]
            self.jobs.start('restoreRegion',lambda cancel,emit:self.store.get_region(self.load_origin,self.load_radius,required_mask=self.mask))
    def ru(self,a,b):return a if self._locale=='ru' else b
    @Property(QObject,constant=True)
    def treeModel(self):return self.tree
    @Property(QObject,constant=True)
    def stockModel(self):return self.stock
    @Property(str,notify=changed)
    def locale(self):return self._locale
    @Property(int,notify=changed)
    def scale(self):return self._scale
    @Property(str,notify=changed)
    def tab(self):return self._tab
    @Property(str,notify=changed)
    def directory(self):return self._directory
    @Property(str,notify=changed)
    def detail(self):return self._detail
    @Property(str,notify=changed)
    def status(self):return self.ru('Командир: ','Commander: ')+self.journal.owner if self.journal.owner else self.ru('Ожидание игрового журнала','Waiting for a game journal')
    def refresh(self):Bridge.refresh(self)
    @Slot(str)
    def setQuery(self,value):self.query=value;self.refresh()
    @Slot(str)
    def setEquipment(self,value):self.equipment=value if value in ('ship','foot') else 'ship';self.refresh()
    @Slot(str)
    def setRegion(self,value):self.region=value;self.refresh()
    @Slot(bool)
    def setOwned(self,value):self.owned=value;self.refresh()
    @Slot(str,str,str,str)
    def selectEngineer(self,name,system,base,parents):Bridge.selectEngineer(self,name,system,base,parents)
    @Slot(str,str)
    def selectMaterial(self,name,stamp):Bridge.selectMaterial(self,name,stamp)
    @Slot(str,result=str)
    def translate(self,text):return tr(str(text))
    @Property(str,constant=True)
    def version(self):return VERSION
    @Property('QVariantMap',notify=changed)
    def ui(self):
        return dict(fullRadius=full_radius(self.origin),copyNotice=self.copy_notice,areaDistance=self.area_distance(),routeDistance=self.route.get('total'),entryDistance=self.route.get('entryDistance',0),hasRoute=bool(self.route.get('systems')),cellCandidates=self._bins.get((math.floor(self.center['x']/self.grid),math.floor(self.center['z']/self.grid)),0),minPlanets=self.min_planets,mask=self.mask,grid=self.grid,palette=self.palette,origin=self.origin_name,radius=str(self.radius),expRadius=self.exp_radius,jump=self.jump,limit=self.limit,extra=self.extra,center=self.center,summary=self._summary,progress=self._progress,cacheStatus=self._cache_status,atlasDataReady=self._atlas_tiles_ready>0 or bool(self._bins),candidateCount=sum(self._bins.values()),inventory=self.inventory_data,invTab=self.inv_tab,travelActive=self.travel_active,prepKind=self.prep_kind,prep=self.prep_settings[self.prep_kind],autoFields=self.prep_auto[self.prep_kind],travel=self.travel_plans.get(self.prep_kind,{}),hudEnabled=self.hud_enabled,hudScale=self.hud_scale,hudAlpha=self.hud_alpha,hudMode=self.hud_mode,nextKey=self.hud_next,hotkeys=dict(self.hotkey_bindings),readySound=self.sound,eddn=bool(self.live.enabled) if self.live else bool(self.store.get('eddnEnabled',True)),delivery=self.delivery,bounds=self.bounds,skipped=len(self.skipped))
    @Property('QVariantList',notify=changed)
    def species(self):
        rows=[];previous=None
        for name,genus,bit,price in sorted(SPECIES,key=lambda item:-item[3]):
            amount=f'{price/1e6:.2f} ({price*5/1e6:.2f})'
            if self._locale=='ru':amount=amount.replace('.',',')
            rows.append(dict(name=tr(name),bit=bit,price=price,label=tr(name)+' — '+amount,checked=bool(bit&self.mask),separator=previous is not None and previous!=price))
            previous=price
        return rows
    @Property(QObject,constant=True)
    def planetModel(self):return self.planets
    @Property(QObject,constant=True)
    def routeModel(self):return self.stops
    @Property(QObject,constant=True)
    def inventoryModel(self):return self.inventory_rows
    @Property(QObject,constant=True)
    def travelModel(self):return self.travel_rows
    @Property('QVariantMap',notify=hudChanged)
    def hud(self):return self._hud
    def chart_data(self):return self._chart
    @Slot(QObject)
    def attachChart(self,chart):
        self.chart=chart;self.update_chart();saved=self.chart_views.get(self._tab)
        if saved:chart.center(*saved)
        else:self.focus_map()
    def remember_chart(self):
        if self.chart and self._tab in ('map','expedition'):
            try:self.chart_views[self._tab]=(self.chart.view.x,self.chart.view.z,self.chart.view.span)
            except RuntimeError:pass
    def update_chart(self):
        if self.chart:
            try:self.chart.configure(self._chart)
            except RuntimeError:self.chart=None
    @Slot(str)
    def setTab(self,value):
        if value in ('map','expedition','preparation','tree','materials','inventory','settings'):
            self.remember_chart();self._tab=value;self._detail='';self.changed.emit()
            if value in ('map','expedition'):
                self.rebuild_chart();saved=self.chart_views.get(value)
                if saved and self.chart:
                    try:self.chart.center(*saved)
                    except RuntimeError:self.chart=None
                elif not saved:self.focus_map()
            if value=='inventory':self.refresh_inventory()
    @Slot(str)
    def setLocale(self,value):
        self._locale=value if value in ('ru','en') else 'ru';set_language(self._locale);self.store.put('language',self._locale);self.refresh();self.rebuild();self.refresh_inventory();self.refresh_travel();self.refresh_hud();self.changed.emit()
    @Slot(int)
    def setScale(self,value):
        self.remember_chart();self._scale=max(50,min(150,value));self.store.put('uiScale',self._scale);self.changed.emit()
    @Slot(str,'QVariant')
    def option(self,key,value):
        try:
            if key=='origin':
                if value not in ('Sol','Colonia','Корабль'):return
                point=self.journal.system if value=='Корабль' else COLONIA if value=='Colonia' else SOL
                if point is None:raise ValueError(self.ru('Нет координат корабля: войди в игру','Ship position unavailable: enter the game'))
                self.origin_name=value;self.origin={k:point[k] for k in ('x','y','z')};self.store.put('heatSource',value);self.store.put('heatOriginSnapshot',self.origin)
            elif key=='radius':self.radius=scope_value('Всё' if str(value)=='All' else value);self.store.put('heatDownloadRadius',self.radius)
            elif key=='palette':self.palette=str(value);self.store.put('mapPalette',self.palette)
            elif key=='minPlanets':self.min_planets=max(1,min(4,int(value)));self.store.put('minCandidatePlanets',self.min_planets)
            elif key=='grid':self.grid=int(value)
            elif key=='expRadius':self.exp_radius=max(50,min(1000,int(value)))
            elif key=='jump':self.jump=str(float(str(value).replace(',','.')));self.store.put('jump',self.jump)
            elif key=='limit':self.limit=max(1,min(200,int(value)))
            elif key=='extra':self.extra=str(value);self.store.put('extraBio',self.extra)
            elif key=='hudEnabled':self.hud_enabled=bool(value);self.store.put('overlayEnabled',self.hud_enabled);self.setup_hotkeys()
            elif key=='hudScale':self.hud_scale=max(50,min(150,int(value)));self.store.put('overlayScale',self.hud_scale)
            elif key=='hudAlpha':self.hud_alpha=max(30,min(100,int(value)));self.store.put('overlayAlpha',self.hud_alpha)
            elif key=='hudMode':self.hud_mode=str(value);self.store.put('overlayMode',self.hud_mode)
            elif key=='nextKey':self.setHotkey('next',str(value));return
            elif key=='readySound':self.sound=bool(value);self.store.put('readySound',self.sound)
            elif key=='eddn':
                if self.live:self.live.enabled=bool(value)
                self.store.put('eddnEnabled',bool(value))
            self.rebuild();self.refresh_hud();self.changed.emit()
            self.save_settings()
            if key in ('origin','grid','radius','minPlanets'):self.recompute_heat()
        except (ValueError,TypeError,KeyError) as e:self.error(str(e))
    @Slot(int,bool)
    def target(self,bit,checked):
        self.mask=(self.mask|bit) if checked else (self.mask&~bit);self.store.put('qtTargetMask',self.mask);self.rebuild();self.recompute_heat();self.changed.emit();self.refresh_hud()
    @Slot(float,float,float,float)
    def setBounds(self,a,b,c,d):
        maximum=full_radius(self.origin)
        if not all(__import__("math").isfinite(v) for v in (a,b,c,d)):return
        a=max(0,min(a,maximum));b=max(a,min(b,maximum));c=max(-6000,min(c,6000));d=max(c,min(d,6000))
        self.bounds=[a,b,c,d];self.rebuild();self.recompute_heat();self.changed.emit()
    @Slot(float,float,str)
    def pick(self,x,z,name):
        self.center=dict(x=x,y=0,z=z);self.store.put('center',self.center)
        if name:self.selected=next((s for s in self.filtered if s['name']==name),None)
        self.rebuild();self.changed.emit()
    def start(self,channel,work):
        if self.busy_channel:self.error(self.ru('Сначала заверши или останови текущую задачу','Finish or cancel the active task first'));return False
        self.busy_channel=channel;self.started=time.monotonic();self._progress=dict(text=self.ru('Загрузка…','Loading…'),percent=-1,elapsed='00:00',busy=True);self.jobs.start(channel,work);self.changed.emit();return True
    @Slot()
    def cancel(self):
        if self.busy_channel:
            channel=self.busy_channel;self.jobs.cancel(channel);self.busy_channel='';self._progress.update(text=self.ru('Остановлено. Готовые части сохранены.','Stopped. Completed parts are saved.'),busy=False);self.changed.emit()
    @Slot(bool)
    def download(self,refresh=False):
        point=dict(self.origin);radius=numeric_radius(self.radius,point);mask=self.mask
        if self.origin_name=='Корабль' and not self.journal.system:self.error(self.ru('Нет координат корабля: войди в игру','Ship position unavailable: enter the game'));return
        self.start('heat',lambda cancel,emit:download_heat(self.heat,radius,cancel,emit,refresh=refresh,origin=point,require_new=True,target_mask=mask,workers=3))
    @Slot(bool)
    def openRegion(self,refresh=False):
        self.jobs.cancel('restoreRegion')
        center=dict(self.center);radius=self.exp_radius;mask=self.mask
        def work(cancel,emit):return load_region(self.store,center,radius,refresh=refresh,progress=lambda msg:emit('status',msg),cancel=cancel,on_partial=lambda data:emit('partial',data),mask=mask,workers=3)
        if self.start('region',work):
            self.load_origin=center;self.load_radius=radius;self._tab='expedition';self.selected=None;self.raw=[];self.rebuild();self.focus_map();self.changed.emit()
    def area_distance(self):
        ship=self.journal.system
        if not ship or not all(isinstance(ship.get(k),(int,float)) for k in ('x','y','z')):
            return -1
        return math.sqrt(sum((self.center[k]-ship[k])**2 for k in ('x','y','z')))
    def recompute_heat(self):
        mask=self.mask;size=self.grid;a,b,c,d=self.bounds;origin=dict(self.origin);minimum=self.min_planets
        radius=numeric_radius(self.radius,origin)
        def work(cancel,emit):return dict(self.heat.common(mask,size,a,b,c,d,cancel=cancel,origin=origin,min_planets=minimum),stats=self.heat.stats(radius,origin=origin,mask=mask))
        self.jobs.start('heatFilter',work)
    def rebuild(self):
        a,b,c,d=self.bounds;self.filtered=filter_systems(self.raw,self.mask,dmin=a,dmax=b,ymin=c,ymax=d,origin=self.origin,min_planets=self.min_planets)
        if self.selected:self.selected=next((s for s in self.filtered if same_system(s,self.selected)),None)
        if not self.selected:self.selected=next((s for s in self.filtered if same_system(s,self.journal.system)),None)
        selected=self.selected or (dict(self.journal.system,bodies=[]) if self.journal.system else None)
        view=system_view(selected,self.journal,self.mask,EXTRA_CHOICES.get(self.extra)) if selected else None
        cards=[];near=nearby_planet(self.journal,self.position)
        for body in (view or {}).get('bodies',[]):
            from bioatlas.mapping import arrival_label
            cards.append(dict(name=short_body(view,body),fullName=body.get('name',''),checks=[dict(c,key=tr(c['key']),value=tr(c['value'])) for c in planet_checks(body)],distance=arrival_label(body),potential=body['payoutPotential']['maximum'],species=tr(', '.join(tr(r['name']) for r in body['speciesRows'])),other=', '.join(tr(r['name'])+' '+f"{r['price']/1e6:.2f}" for r in body.get('otherRows',[])),nearby=body.get('name')==near,physical=tr(physical_line(body)),detailsSpecies=[dict(r,name=tr(r['name']),status=tr(r['status'])) for r in body['speciesRows']]))
        self.planets.replace(cards)
        nav=navigation_view(self.route,self.journal.system,self.pending,self.visited,self.skipped,self.nav,jump=self.jump)
        self._summary=dict(name=(view or {}).get('name',''),y=(view or {}).get('y',0),potential=(view or {}).get('payoutPotential',{}).get('maximum',0),planetCount=len(cards),systems=len(self.filtered),navigation=tr(nav['text']),visited=len(self.visited),target=(nav.get('target') or {}).get('name',''),routeGoal=nav['goal']+1,routeTotal=nav['total'],routeVisited=nav['visited'],routeSkipped=sum(s['name'] in self.skipped and s['name'] not in self.visited for s in self.route.get('systems',[])),targetHere=same_system(nav.get('target'),self.journal.system),candidates=sum(len(s.get('bodies',[])) for s in self.filtered))
        self.stops.replace([dict(name=s['name'],index=i+1,visited=s['name'] in self.visited,skipped=s['name'] in self.skipped) for i,s in enumerate(self.route.get('systems',[]))]);self.rebuild_chart();self.changed.emit()
    def rebuild_chart(self):
        expedition=self._tab=='expedition';self._chart=dict(bins=cells(self.filtered,100) if expedition else self._bins,stars=self.filtered if expedition else [],route=self.route.get('systems',[]) if expedition else [],player=self.journal.system,target=self._summary.get('target','') if expedition else '',selection=self.selected if expedition and self.selected else self.center,size=100 if expedition else self.grid,palette=self.palette,radius=self.load_radius or self.exp_radius if expedition else self.radius,origin=self.load_origin or self.center if expedition else self.origin,russian=self._locale=='ru');self.chartChanged.emit()
    @Slot()
    def focus_map(self):
        if self._tab=='expedition':p=self.load_origin or self.center;span=(self.load_radius or self.exp_radius)*2.4
        else:p=self.origin;span=min(105000,numeric_radius(self.radius,self.origin)*2.4)
        if span>=94000:p=dict(x=0,z=25000);span=94000
        self.focusChart.emit(p['x'],p['z'],span)
    @Slot()
    def centerShip(self):
        if self.journal.system:p=self.journal.system;self.focusChart.emit(p['x'],p['z'],(self.exp_radius*2.4 if self._tab=='expedition' else numeric_radius(self.radius,self.origin)*2.4))
        else:self.error(self.ru('Положение корабля пока неизвестно','Ship position is not available yet'))
    @Slot()
    def planRoute(self):
        systems=[s for s in self.filtered if s['name'] not in self.visited and s['name'] not in self.skipped];origin=dict(self.journal.system or self.load_origin or self.center)
        try:jump=float(self.jump)
        except ValueError:self.error('Неверная дальность / Invalid jump range');return
        self.start('route',lambda cancel,emit:plan_route(systems,origin,self.limit,jump,cancel=cancel))
    @Slot(str)
    def selectStop(self,name):self.selected=next((s for s in self.raw if s['name']==name),None);self.rebuild()
    @Slot()
    def copyRouteTarget(self):
        nav=navigation_view(self.route,self.journal.system,self.pending,self.visited,self.skipped,self.nav,jump=self.jump)
        target=nav.get('target')
        if target:self.copy(target['name'])

    @Slot()
    def copyCurrent(self):
        name=(self.selected or {}).get('name') or self._summary.get('name')
        if name:self.copy(name)
        else:self.error(self.ru('Выбери систему для копирования','Select a system to copy'))
    @Slot()
    def previousTarget(self):
        rows=self.route.get('systems',[])
        if not rows:return
        at=next((i for i,s in enumerate(rows) if same_system(s,self.selected)),0);self.selected=rows[max(0,at-1)];self.pending=self.selected['name'];self.copy(self.pending);self.rebuild();self.refresh_hud();self.save_route()
    @Slot(int,result='QVariantMap')
    def planetInfo(self,index):return self.planets.rows[index] if 0<=index<len(self.planets.rows) else {}
    def copy(self,text):
        QGuiApplication.clipboard().setText(str(text));self.copy_notice=self.ru('Скопировано: ','Copied: ')+str(text);self._detail=self.copy_notice;self.copy_timer.start();self.refresh_hud();self.changed.emit()
    def clear_copy_notice(self):
        if self._detail==self.copy_notice:self._detail=''
        self.copy_notice='';self.refresh_hud();self.changed.emit()
    @Slot()
    def nextTarget(self):self.advance_target(False)
    def advance_target(self,hud=False):
        kind = ('carrier' if self.carrier_menu.visible(self.journal,self.position) else self.travel_active) if hud else (self.prep_kind if self._tab=='preparation' else self.travel_active)
        if (hud or self._tab == 'preparation') and kind in ('carrier','neutron'):
            self.advance_travel_step(kind)
        else:
            rows=self.route.get('systems',[])
            anchor=(self.selected or {}).get('name') or self.pending
            index=next((i for i,s in enumerate(rows) if s['name']==anchor),-1)
            target=next((s for s in rows[index+1:] if s['name'] not in self.visited and s['name'] not in self.skipped and not same_system(s,self.journal.system)),None)
            if target:self.pending=target['name'];self.selected=target;self.rebuild();self.copy(target['name']);self.refresh_hud();self.save_route()
            else:self._detail=self.ru('Оставшихся целей нет','No remaining targets');self.changed.emit()
    @Slot()
    def skip(self):
        if self.selected:self.skipped.add(self.selected['name']);self.store.save_progress([],[],self.skipped);self.nextTarget();self.rebuild()
    @Slot()
    def clearSkipped(self):self.skipped.clear();self.store.save_progress([],[],[]);self.rebuild()
    @Slot(str,object)
    def on_event(self,kind,value):
        if self.closed:return
        if kind=='journal':
            directory,snapshot,visited=value
            if directory!=self._directory:return
            previous=self.journal.system;owner=self.journal.owner
            self.journal=Journal(snapshot);self.state=snapshot;self.visited=set(visited);self.refresh();self.sync_preparation();self.advance_travel();self.rebuild();self.refresh_inventory();self.refresh_hud()
            if owner!=self.journal.owner or not same_system(previous,self.journal.system):
                self.selected=next((s for s in self.filtered if same_system(s,self.journal.system)),None);self.rebuild()
        elif kind=='position':
            if value[0]==self._directory:self.position=value[1];self.refresh_hud()
        elif kind=='navroute':
            if value[0]==self._directory:self.nav=value[1];self.rebuild();self.refresh_hud()
        elif kind=='eddn':
            from bioatlas.delivery import receipt_text
            enabled,counts,error=value;receipts=self.store.get('eddnReceipts',[])
            labels={'pending':self.ru('В очереди','Pending'),'sent':self.ru('Отправлено','Sent'),'rejected':self.ru('Отклонено','Rejected')}
            self.delivery='EDDN: '+(' / '.join(labels.get(k,k)+': '+str(n) for k,n in counts.items()) or self.ru('очередь пуста','queue empty'))+(' / '+tr(error) if error else '')+'\n'+tr(receipt_text(receipts[-1] if receipts else None));self.changed.emit()
        elif kind in ('service_error','hotkey_error'):self.error(str(value))
        elif kind=='hotkey':
            if self.hud_enabled and (self._game or not self.hud_locked):
                if value=='next':self.advance_target(True)
                elif value=='lock':self.lockHud()
                elif value=='show':self.collapseHud()
    @Slot(QObject)
    def attachHud(self,window):
        self._hud_window=window;saved=self.store.get('qtHudPosition')
        if isinstance(saved,list) and len(saved)==2:
            rect=window.screen().availableGeometry();window.setPosition(max(rect.left(),min(int(saved[0]),rect.right()-window.width()+1)),max(rect.top(),min(int(saved[1]),rect.bottom()-window.height()+1)));window.setProperty('positioned',True)
        window.xChanged.connect(self.save_hud_position);window.yChanged.connect(self.save_hud_position)
    def save_hud_position(self):
        if self._hud_window and not self.hud_locked:self.store.put('qtHudPosition',[self._hud_window.x(),self._hud_window.y()])
    def error(self,text):self._detail=tr(text);self.changed.emit()
    def poll(self):
        for event in self.jobs.drain():
            if not self.jobs.current(event):continue
            channel,kind,value=event.channel,event.kind,event.value
            if channel=='heatFilter':
                if kind=='done':
                    self._bins=value['heat'];s=value['stats'];self._atlas_tiles_ready=s['done'];self._cache_status=tr(self.origin_name)+' / '+str(s['done'])+' / '+str(s['total'])+self.ru(' частей',' parts')+' / '+str(s.get('newest') or '—')+' UTC';self.rebuild_chart();self.changed.emit()
                elif kind=='error':self.error(value)
                continue
            if channel=='restoreRegion':
                if kind=='done' and value:self.raw=value['systems'];self.rebuild()
                continue
            if channel=='inventoryView':
                if kind=='done':self.inventory_data=value;self.inventory_rows.replace([dict(r,species=tr(r.get('species',''))) for r in value.get(self.inv_tab,[])]);self.changed.emit()
                elif kind=='error':self.error(value)
                continue
            if kind=='status':self._progress['text']=tr(str(value));self.changed.emit()
            elif channel=='heat' and kind in ('progress','tile'):
                done=value.get('runDone',0);total=value.get('runTotal',0);self._progress.update(percent=min(99,int(done*100/total)) if total else -1,text=self.ru('Загрузка частей: ','Loading parts: ')+str(done)+' / '+str(total));self.changed.emit()
                if kind=='tile':self.recompute_heat()
            elif channel=='region' and kind=='partial':self.raw=value['systems'];self.rebuild()
            elif kind in ('done','error'):
                self.busy_channel='';self._progress.update(busy=False,percent=100 if kind=='done' else self._progress['percent'],text=self.ru('Завершено','Completed') if kind=='done' else tr(str(value)))
                if kind=='error':self.error(str(value))
                elif channel=='region':self.raw=value['systems'];self._progress['text']=tr(value.get('source','Spansh'))+' / '+value.get('fetchedAt','');self.rebuild()
                elif channel=='route':self.route=value;self.selected=next(iter(value.get('systems',[])),None);self.pending=(self.selected or {}).get('name');self.copy_notice='';self.save_route();self.travel_active='expedition';self.store.put('travelActive',self.travel_active);self.rebuild();self.refresh_hud()
                elif channel=='heat':self.recompute_heat();self._progress['text']=self.ru('Карта загружена','Map loaded')+' / '+str(value.get('newest',''))
                elif channel=='travel':self.travel_plans[value['kind']]=value;self.save_travel();self.refresh_travel()
                elif channel=='inventory':self.refresh_inventory()
                elif channel=='verify':
                    from bioatlas.delivery import check_text
                    self.delivery=tr(check_text(value));self.changed.emit()
                self.changed.emit()
        if os.name=='nt':self.windows_poll()
    def tick(self):
        if self.busy_channel:
            secs=int(time.monotonic()-self.started);self._progress['elapsed']=f'{secs//60:02}:{secs%60:02}';self.changed.emit()
        self.refresh_hud()
    @Slot()
    def chooseDirectory(self):
        value=QFileDialog.getExistingDirectory(None,'Elite Dangerous',self._directory)
        if value:
            self._directory=str(Path(value).resolve());self.store.put('journalDir',self._directory);self.state={};self.journal=Journal();self.visited=set();self.position=None;self.nav=None
            if self.live:self.live.set_directory(self._directory)
            self.refresh();self.rebuild();self.refresh_inventory();self.refresh_hud();self.changed.emit()
    def refresh_inventory(self):
        owner=self._inventory_owner or self.journal.owner
        self.inventory_rows.replace([dict(r,species=tr(r.get('species',''))) for r in self.inventory_data.get(self.inv_tab,[])])
        self.jobs.start('inventoryView',lambda cancel,emit:self.store.inventory(owner));self.changed.emit()
    @Slot(str)
    def inventoryOwner(self,owner):self._inventory_owner=owner;self.refresh_inventory()
    @Slot(str)
    def inventoryTab(self,value):self.inv_tab=value if value in ('ready','sales') else 'ready';self.refresh_inventory()
    @Slot()
    def importInventory(self):
        if not self._directory:self.chooseDirectory()
        if self._directory:self.start('inventory',lambda cancel,emit:import_journals(self.store,self._directory,cancel,emit))
    @Slot()
    def exportInventory(self):self.export_rows(self.inventory_rows.rows,'BioAtlas-inventory.csv')
    def export_rows(self,rows,name):
        path,_=QFileDialog.getSaveFileName(None,self.ru('Экспорт','Export'),name,'CSV (*.csv)')
        if path:
            try:
                keys=list(dict.fromkeys(k for r in rows for k,v in r.items() if not isinstance(v,(dict,list))))
                with open(path,'w',encoding='utf-8-sig',newline='') as f:
                    writer=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
                self.error(self.ru('Файл сохранён','File saved'))
            except OSError as e:self.error(str(e))
    @Slot()
    def backup(self):
        path,_=QFileDialog.getSaveFileName(None,self.ru('Резервная копия','Backup'),'BioAtlas-backup.sqlite','SQLite (*.sqlite)')
        if path:
            try:self.store.backup(path);self.error(self.ru('Резервная копия сохранена','Backup saved'))
            except Exception as e:self.error(str(e))
    def sync_preparation(self):
        owner=self.journal.owner
        if owner and self.prep_owner and owner!=self.prep_owner:
            for kind,keys in AUTO_FIELDS.items():
                for key in keys:self.prep_auto[kind][key]=True;self.prep_settings[kind][key]=''
            for key in ('cargo','stock'):self.prep_settings['carrier'][key]=''
        if owner:self.prep_owner=owner
        obs=sources(self.journal)
        for kind,fields in AUTO_FIELDS.items():
            for key in fields:
                if self.prep_auto[kind][key]:self.prep_settings[kind][key]=field_text(obs[kind].get(key))
        self.save_travel()
    def save_travel(self):
        self.store.put('travelRoutes',self.travel_plans);self.store.put('travelActive',self.travel_active);self.store.put('prepOwner',self.prep_owner)
        for kind in ('carrier','neutron'):self.store.put('prepSettings:'+kind,self.prep_settings[kind]);self.store.put('prepAuto:'+kind,self.prep_auto[kind])
    @Slot(str)
    def prepKind(self,kind):
        if kind in ('carrier','neutron'):self.prep_kind=kind;self.refresh_travel();self.changed.emit()
    @Slot(str,str)
    def prepField(self,key,value):
        if key in DEFAULT_PREP:
            self.prep_settings[self.prep_kind][key]=value
            if key in self.prep_auto[self.prep_kind]:self.prep_auto[self.prep_kind][key]=False
            self.save_travel();self.changed.emit()
    @Slot(str,bool)
    def prepAuto(self,key,enabled):
        if key in self.prep_auto[self.prep_kind]:self.prep_auto[self.prep_kind][key]=enabled;self.sync_preparation();self.changed.emit()
    @Slot()
    def plotTravel(self):
        kind=self.prep_kind;settings=dict(self.prep_settings[kind]);self.start('travel',lambda cancel,emit:travel.plot(kind,settings,cancel,emit))
    def refresh_travel(self):
        plan=self.travel_plans.get(self.prep_kind,{})
        rows=plan.get('calculation',{}).get('planned',{}).get('rows',[])
        self.travel_rows.replace([dict(index=i+1,name=s['name'],distance=s.get('distance'),fuel=rows[i].get('fuel') if i<len(rows) else None,remaining=rows[i].get('remaining') if i<len(rows) else None,boost=s.get('boost'),refuel=s.get('refuel'),current=i==plan.get('index',0)) for i,s in enumerate(plan.get('steps',[]))]);self.changed.emit()
    @Slot(str)
    def activateTravel(self,kind):
        if kind in ('carrier','neutron'):
            plan=self.travel_plans.get(kind)
            if not plan:self.error(self.ru('Сначала составь маршрут','Plot a route first'));return
            # Manual step navigation works without a loaded game journal.
            if plan.get('owner') and plan['owner']!=self.journal.owner:self.error(self.ru('Маршрут другого командира. Составь заново.','This route belongs to another commander. Plot it again.'));return
            if not plan.get('activatedAt'):
                plan['activatedAt']=datetime.now(timezone.utc).isoformat()
                if self.journal.owner:plan['owner']=self.journal.owner
        self.travel_active=kind;self.save_travel();self.refresh_hud();self.changed.emit()
    def advance_travel(self):
        for plan in self.travel_plans.values():
            for event in self.journal.travel_events:
                if travel.advance(plan,event):self.save_travel();self.refresh_travel()
    @Slot()
    def exportTravel(self):self.export_rows(self.travel_rows.rows,'BioAtlas-route.csv')
    def advance_travel_step(self,kind):
        plan=self.travel_plans.get(kind)
        if not plan or not plan.get('steps'):
            self.error(self.ru('Сначала составь маршрут','Plot a route first'))
            return
        stop=travel.next_stop(plan)
        if not stop:
            self._detail=self.ru('Маршрут завершён','Route complete')
            self.changed.emit()
            return
        if plan.get('owner') and self.journal.owner and plan['owner']!=self.journal.owner:
            self.error(self.ru('Этот маршрут принадлежит другому командиру.', 'Route belongs to another commander.'))
            return
        # Arming only copies the target. Arrival is confirmed from the journal;
        # a second F11 cannot skip the target before the jump.
        travel.arm_target(plan,self.journal.owner)
        self.save_travel()
        self.refresh_travel()
        self.refresh_hud()
        self.copy(stop['name'])
    @Slot()
    def nextTravel(self):
        self.advance_travel_step(self.prep_kind)
    @Slot(int)
    def manualTravel(self,index):
        plan=self.travel_plans.get(self.prep_kind)
        if plan and 0<=index<len(plan.get('steps',[])):
            plan['index']=index;travel.disarm_target(plan);self.save_travel();self.refresh_travel();self.refresh_hud()
    @Slot(str)
    def copyText(self,text):self.copy(text)
    @Slot()
    def verifyDelivery(self):
        receipts=self.store.get('eddnReceipts',[])
        if not receipts:self.error(self.ru('Пока нет подтверждений отправки','No upload receipts yet'));return
        from bioatlas.delivery import check_spansh
        receipt=next((r for r in reversed(receipts) if r.get('message',{}).get('BodyName')),None)
        if receipt:self.start('verify',lambda cancel,emit:check_spansh(receipt))
    @Slot(str)
    def openDelivery(self,service):
        from bioatlas.delivery import database_link
        receipts=self.store.get('eddnReceipts',[]);url=database_link(receipts[-1],service) if receipts else None
        if url:QDesktopServices.openUrl(QUrl(url))
    @Slot()
    def exportDelivery(self):
        path,_=QFileDialog.getSaveFileName(None,'EDDN','BioAtlas-EDDN.json','JSON (*.json)')
        if path:
            try:Path(path).write_text(json.dumps(dict(receipts=self.store.get('eddnReceipts',[]),outbox=self.store.outbox_counts()),ensure_ascii=False,indent=2),encoding='utf-8')
            except OSError as e:self.error(str(e))
    def refresh_hud(self):
        nav=navigation_view(self.route,self.journal.system,self.pending,self.visited,self.skipped,self.nav,jump=self.jump)
        data=dict(location=tr('Система: ')+(self.journal.system or {}).get('name',tr('Ожидание игрового журнала')),title=tr('ЦЕЛЬ МАРШРУТА'),target=(nav.get('target') or {}).get('name',''),detail=tr(nav['text']),badge=f"{nav['visited']:02} / {nav['total']:02}",cards=[],mode='ship')
        menu=self.carrier_menu.visible(self.journal,self.position)
        plan=self.travel_plans.get('carrier' if menu else self.travel_active)
        if (menu or self.travel_active in ('carrier','neutron')) and plan and (not plan.get('owner') or plan.get('owner')==self.journal.owner):
            info=travel.hud(plan);data.update(title=tr(info['title']),target=info['target'],badge=info['badge'],detail=tr(info['detail']),mode='travel')
        elif menu:
            info=carrier_overview(self.journal)
            if info:data.update(title=tr(info['title']),target=info['target'],badge=info['badge'],detail=tr(info['detail']),mode='travel')
        elif self.journal.in_transit:
            data.update(title=self.ru('А вы знали?','Did you know?'),target='',detail=self.facts.text(str((self.journal.system or {}).get('jumpStartedAt',''))),badge='',mode='fact')
        elif scene(self.journal,self.position,self.hud_mode)=='surface':
            sample=sampling_view(self.journal,self.position);title,message,detail=sample_text(sample);data.update(location=tr('Локация: ')+sample.get('bodyName',''),title=tr(title),target=tr(message),detail=tr(detail),badge='',mode='surface')
            ready=sample.get('state')=='ready'
            if ready and not self._was_ready and self.sound and os.name=='nt':
                import winsound
                winsound.MessageBeep(winsound.MB_OK)
            self._was_ready=ready
        else:
            cards=ship_planets(self.journal,self.raw,self.mask,size=None,nearby=nearby_planet(self.journal,self.position),extra_minimum=EXTRA_CHOICES.get(self.extra)).get('cards',[])
            data['cards']=[dict(c,species=tr(c.get('species','')),other=tr(c.get('other','')),checks=[dict(k,key=tr(k['key']),value=tr(k['value'])) for k in c['checks']]) for c in cards]
        data.update(copyNotice=self.copy_notice,enabled=self.hud_enabled,visible=self.hud_enabled and self._game,collapsed=self.hud_collapsed,locked=self.hud_locked,scale=self.hud_scale/100,alpha=self.hud_alpha/100,nextKey=self.hud_next,hotkeys=dict(self.hotkey_bindings))
        if data!=self._hud:self._hud=data;self.hudChanged.emit()
    @Slot()
    def collapseHud(self):self.hud_collapsed=not self.hud_collapsed;self.store.put('overlayCollapsed',self.hud_collapsed);self.refresh_hud()
    @Slot()
    def lockHud(self):self.hud_locked=not self.hud_locked;self.refresh_hud()
    @Slot()
    def resetHud(self):
        self.store.put('qtHudPosition',None);self.hud_locked=True;self.hud_collapsed=False
        if self._hud_window:
            screen=self._hud_window.screen().geometry();self._hud_window.setPosition(screen.right()+1-self._hud_window.width(),screen.top())
        self.refresh_hud()
    def windows_poll(self):
        import ctypes
        from ctypes import wintypes
        user=ctypes.windll.user32;user.GetForegroundWindow.restype=wintypes.HWND;hwnd=user.GetForegroundWindow();pid=wintypes.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if self._foreground_cache[0]!=pid.value:
            from bioatlas.window_process import process_image
            self._foreground_cache=(pid.value,process_image(pid.value))
        from bioatlas.navigation import game_in_foreground
        own=self._hud_window and int(self._hud_window.winId());control=self._control_window and int(self._control_window.winId());self._game=game_in_foreground('',pid.value,os.getpid(),hwnd,own,self.hud_locked,self._foreground_cache[1],control)
        # Registered by the OS, so hotkeys have no key-repeat toggling and work
        # while the click-through overlay is above the game.
        if self.keys:self.keys.set_enabled(self._game)
        self.refresh_hud()
    def close(self):
        if self.closed:return
        self.closed=True
        self.timer.stop();self.clock.stop();self.jobs.close()
        if self.live:self.live.close()
        if self.keys:self.keys.close()
        self.save_travel()
        self.save_settings()
        self.save_route()
    def setup_hotkeys(self):
        from hotkeys import Hotkeys
        if self.keys:self.keys.close()
        self.keys=Hotkeys(lambda k,v:self.serviceMessage.emit(k,v),self.hotkey_bindings) if self.hud_enabled else None
        if self.keys:self.keys.set_enabled(self._game)
    @Slot(str,str,result=bool)
    def setHotkey(self,action,value):
        try:self.hotkey_bindings=change_binding(self.hotkey_bindings,action,value)
        except ValueError as e:self.error(str(e));return False
        self.hud_next=self.hotkey_bindings['next'];self.store.put('overlayHotkeys',self.hotkey_bindings);self.store.put('overlayNextKey',self.hud_next);self.setup_hotkeys();self.refresh_hud();self.changed.emit();return True
    @Slot(str,int,int,result=bool)
    def recordHotkey(self,action,key,modifiers):
        try:text=QKeySequence(key | (modifiers & 0x1e000000)).toString(QKeySequence.PortableText)
        except (ValueError,OverflowError):return False
        return self.setHotkey(action,text)
    @Slot()
    def resetHotkeys(self):
        self.hotkey_bindings=dict(DEFAULTS);self.hud_next=self.hotkey_bindings['next'];self.store.put('overlayHotkeys',self.hotkey_bindings);self.store.put('overlayNextKey',self.hud_next);self.setup_hotkeys();self.refresh_hud();self.changed.emit()
    def save_settings(self):
        previous=self.store.get('settings',{});previous.update(dict(radius=self.exp_radius,jump=self.jump,limit=self.limit,grids=dict(atlas=self.grid,expedition=100)))
        previous.update({k:str(v) for k,v in zip(('dmin','dmax','ymin','ymax'),self.bounds)});self.store.put('settings',previous)
    def save_route(self):
        self.store.save_route(dict(route=self.route,active=0,scope=[self.load_origin['x'],self.load_origin['z'],self.load_radius] if self.load_origin and self.load_radius else None,navigationTarget=self.pending,filterOrigin=self.origin))
