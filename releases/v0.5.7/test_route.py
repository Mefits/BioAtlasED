"""Synthetic BioAtlasED demo: isolated DB, no Elite journals, no live services."""
import argparse, os, random, sys, tempfile, time
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('source',type=Path)
p.add_argument('--shots',type=Path)
p.add_argument('--locale',default='ru')
p.add_argument('--size',default='1440x900')
p.add_argument('--scale',type=int,default=100)
args=p.parse_args()
sys.path.insert(0,str(args.source.resolve()))
if os.name == 'nt':
    qt=Path(sys.executable).resolve().parent/'Lib'/'PySide6'
    if qt.is_dir():
        os.environ['QT_PLUGIN_PATH']=str(qt/'plugins')
        os.environ['QML_IMPORT_PATH']=str(qt/'qml')
from PySide6.QtWidgets import QApplication
from PySide6.QtQuick import QQuickItem
from PySide6.QtQml import QQmlApplicationEngine,qmlRegisterType
from PySide6.QtCore import QUrl,Qt,Slot,QEvent
from PySide6.QtGui import QGuiApplication,QMouseEvent
from full_controller import FullBridge
from map_item import Chart
from bioatlas.core import cells
app=QApplication([])
profile=tempfile.TemporaryDirectory(prefix='bioatlased-ui-')
class DemoBridge(FullBridge):
    @Slot(bool)
    def download(self,refresh=False):
        self._detail=self.ru('Демо: используются локальные данные','Demo: using local data only')
        self.changed.emit()

    @Slot(bool)
    def openRegion(self,refresh=False):
        from bioatlas.core import distance
        self.load_origin=dict(self.center)
        self.load_radius=self.exp_radius
        self.raw=[s for s in systems if distance(s,self.center)<=self.exp_radius]
        self.selected=None
        self.journal.system=dict(name='Demo Transit',x=860,y=0,z=250,address=9001)
        self.setTab('expedition');self.rebuild();self.focus_map()

    @Slot()
    def chooseDirectory(self):
        self._detail=self.ru('Демо: чтение журнала отключено','Demo: game journal disabled')
        self.changed.emit()

    def recompute_heat(self):
        if 'systems' in globals():
            from bioatlas.core import filter_systems
            a,b,c,d=self.bounds
            self._bins=cells(filter_systems(systems,self.mask,dmin=a,dmax=b,ymin=c,ymax=d,origin=self.origin,min_planets=self.min_planets),self.grid)
            self.rebuild_chart();self.changed.emit()

bridge=DemoBridge(start_live=False,profile=Path(profile.name)/'atlas.sqlite')
bridge.store.put('eddnEnabled',False)
bridge._directory=''
bridge.setLocale(args.locale)
bridge.setScale(args.scale)
bridge.jobs.cancel('heatFilter')
rnd=random.Random(248)
systems=[]
for cluster,(x,z,n,sigma) in enumerate([(-1200,850,46,450),(1180,-520,42,370),(-920,-1100,32,520),(1500,1580,22,420),(960,310,11,150)]):
    for i in range(n):
        name=f"Demo Sector {chr(65+cluster)}-{i+1:02d}"
        bodies=[dict(name=f'{name} {j+1}',id=j+1,profileMask=bit,arrivalDistance=90+j*400,subType='Rocky body',terraformingState='Not terraformable') for j,bit in enumerate(rnd.choice([(1,),(1,8),(8,1,1024),(2048,1)]))]
        systems.append(dict(name=name,x=rnd.gauss(x,sigma),y=rnd.uniform(-90,90),z=rnd.gauss(z,sigma),bodies=bodies))
bridge.radius=3000
bridge.exp_radius=500
bridge.jump='180'
bridge.center=dict(x=960,y=0,z=310)
bridge.recompute_heat()
bridge._cache_status=bridge.ru('Демонстрационные данные · локально','Demo data · local only')
bridge.rebuild()
qmlRegisterType(Chart,'BioAtlas',1,0,'Chart')
engine=QQmlApplicationEngine()
engine.rootContext().setContextProperty('bridge',bridge)
engine.load(QUrl.fromLocalFile(str(args.source.resolve()/'qml/Main.qml')))
assert engine.rootObjects(),'QML load failed'
root=engine.rootObjects()[0]
w,h=map(int,args.size.split('x'));root.resize(w,h)
if not args.shots:root.setTitle('BioAtlasED 0.5.6 · Editorial 02 · Local demo data')
app.aboutToQuit.connect(bridge.close)

def wait(ms=180):
    until=time.monotonic()+ms/1000
    while time.monotonic()<until: app.processEvents();time.sleep(.01)
def shot(name):
    if not args.shots:return
    args.shots.mkdir(parents=True,exist_ok=True)
    wait(240)
    assert root.grabWindow().save(str(args.shots/(name+'.png')))
def click(item):
    point=item.mapToScene(item.boundingRect().center())
    left=Qt.MouseButton.LeftButton
    for kind,buttons in ((QEvent.Type.MouseButtonPress,left),(QEvent.Type.MouseButtonRelease,Qt.MouseButton.NoButton)):
        app.sendEvent(root,QMouseEvent(kind,point,point,left,buttons,Qt.KeyboardModifier.NoModifier))

def expedition():
    open_area=root.findChild(QQuickItem,'openSurveyArea')
    if open_area:
        assert bridge.ui['cellCandidates']==bridge._bins[(1,0)] and bridge.ui['cellCandidates']>0
        click(open_area)
    else:bridge.openRegion()
    assert bridge.tab=='expedition'
    # Restrict both A/B captures to the identical eleven-system survey fixture.
    bridge.raw=systems[-11:];bridge.rebuild();wait(150)
    plan=root.findChild(QQuickItem,'planRouteButton')
    assert plan
    assert plan.property('enabled')
    shot('area-ready')
    click(plan)
    limit=time.monotonic()+6
    while bridge.ui['progress']['busy'] and time.monotonic()<limit:wait(40)
    assert len(bridge.route['systems'])==11,bridge.route
    wait()
wait()
shot('map')
if args.shots and root.findChild(QQuickItem,'areaDistanceLabel'):
    assert bridge.version == '0.5.7'
    assert bridge.ui['areaDistance']==-1
    find=lambda name:root.findChild(QQuickItem,name)
    assert find('refreshAtlasData').property('visible')
    original_bins=bridge._bins
    bridge._bins={};bridge._cache_status='Sol / 0 / 8';bridge.rebuild();wait()
    assert find('downloadAtlasData').property('visible')
    assert not find('refreshAtlasData').property('visible')
    bridge._atlas_tiles_ready=1;bridge.rebuild();wait()
    assert find('refreshAtlasData').property('visible')
    assert not find('downloadAtlasData').property('visible')
    bridge._bins=original_bins;bridge.rebuild()
    bridge.journal.system=dict(name='Demo Transit',x=860,y=0,z=250,address=9001)
    bridge.rebuild()
    assert abs(bridge.ui['areaDistance']-116.6190379)<1e-5
    shot('map-known-position')
if args.shots:
    expedition();shot('expedition')
    target=root.findChild(QQuickItem,'copyRouteTarget')
    if target:
        target_name=bridge.ui['summary']['target']
        inspected=bridge.route['systems'][-1]['name'];bridge.selectStop(inspected)
        assert bridge.ui['summary']['name']==inspected and bridge.ui['summary']['target']==target_name
        click(target)
        assert QGuiApplication.clipboard().text()==target_name
        assert not bridge.visited and not bridge.skipped and bridge.ui['summary']['target']==target_name
        shot('inspecting')
        bridge.clear_copy_notice()
        if root.findChild(QQuickItem,'routeEmptyHint'):
            find=lambda name:root.findChild(QQuickItem,name)
            assert not find('skipActiveStop').property('visible')
            assert not find('nextSystem').property('visible')
            assert find('showActiveStop').property('visible')
            click(find('showActiveStop'));wait()
            assert bridge.ui['summary']['name']==target_name
            assert not find('nextSystem').property('enabled')
            route_sig=[x['name'] for x in bridge.route['systems']]
            assert bridge.ui['routeDistance']>0
            active=dict(bridge.route['systems'][0])
            bridge.journal.system=active
            bridge.visited.add(active['name'])
            bridge.rebuild();wait()
            assert find('nextSystem').property('enabled')
            shot('arrived')
            click(find('nextSystem'));wait()
            assert bridge.ui['summary']['target']==route_sig[1]
            assert bridge.visited=={route_sig[0]}
            assert find('skipActiveStop').property('visible')
            click(find('skipActiveStop'));wait()
            assert bridge.ui['summary']['target']==route_sig[2]
            assert bridge.skipped=={route_sig[1]}
            assert bridge.ui['summary']['routeSkipped']==1 and bridge.ui['summary']['routeVisited']==1
            assert route_sig==[x['name'] for x in bridge.route['systems']]
            bridge.visited.update(route_sig[2:])
            bridge.pending=None
            bridge.rebuild();wait()
            assert not bridge.ui['summary']['target'] and bridge.ui['summary']['routeVisited']==10
            assert not find('copyRouteTarget').property('visible')
            shot('completed')
        bridge.route={};bridge.pending=None;bridge.selected=None;bridge.raw=[];bridge.rebuild();wait()
        if root.findChild(QQuickItem,'routeEmptyHint'):
            assert not root.findChild(QQuickItem,'planRouteButton').property('enabled')
        shot('no-route')
    bridge.close();del root;del engine
    print('ok:',args.locale,args.size,args.scale,flush=True)
else:
    sys.exit(app.exec())
