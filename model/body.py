"""E29 exterior study. Longitudinal X is positive towards the tail."""
from math import cos, exp, pi, sin, sqrt
from geometry import box, lerp, line, mesh, patch, points, spline

FRONT, REAR = -2.5085, 2.5085
AXLES = (-1.513, 1.495)
WHEEL_Z = .366
ARCH_R = .397
WIDTH = [(FRONT,.855),(-2.37,.914),(-1.85,.974),(-1.48,.985),(-.92,.968),
         (-.25,.957),(.62,.967),(1.46,.985),(1.92,.978),(2.32,.94),(REAR,.879)]
BELT = [(FRONT,.659),(-2.32,.741),(-1.84,.856),(-1.42,.906),(-.87,.933),
        (-.24,.945),(.48,.973),(1.15,1.014),(1.66,1.052),(2.08,1.019),(REAR,.936)]
CROWN = [(FRONT,.663),(-2.30,.744),(-1.78,.842),(-1.28,.894),(-.84,.924),
         (.42,.951),(1.35,1.003),(1.95,1.023),(2.25,.984),(REAR,.931)]
CANOPY = [(-1.09,.916),(-.90,1.014),(-.61,1.166),(-.34,1.281),
          (-.08,1.365),(.19,1.411),(.43,1.4238),(.68,1.417),(.91,1.392),
          (1.18,1.331),(1.49,1.241),(1.74,1.161),(2.03,1.069),(2.31,.979)]
GLASS_BASE = [(-1.09,.812),(-.72,.852),(-.20,.865),(.55,.875),(1.09,.854),
              (1.65,.820),(2.31,.718)]
# Upper and lower outlines digitized against the factory broadside photograph.
# Heights converge above the rising rear shoulder, leaving the thick metal C-pillar.
SIDE_UPPER = [(-.91,.939),(-.78,1.026),(-.56,1.151),(-.30,1.258),
              (-.035,1.327),(.25,1.350),(.53,1.345),(.85,1.322),
              (1.12,1.286),(1.39,1.229),(1.54,1.182),(1.586,1.148),(1.598,1.123)]
SIDE_LOWER = [(-.91,.938),(-.78,.942),(-.25,.956),(.25,.974),(.72,.995),
              (1.09,1.021),(1.36,1.050),(1.52,1.073),(1.578,1.091),(1.598,1.122)]


def width(x): return spline(WIDTH, x)
def belt(x): return spline(BELT, x)


def bottom(x):
    z = .205 + .018*(abs(x)/2.51)**2
    for axle in AXLES:
        d = abs(x-axle)
        r = ARCH_R
        if d <= r:
            return WHEEL_Z + sqrt(max(0,r*r-d*d))
        if d < r+.035:
            return lerp(WHEEL_Z,z,(d-r)/.035)
    return z


def end_bias(x, t, u=0):
    front = max(0,1-(x-FRONT)/.66)**2
    rear = max(0,1-(REAR-x)/.55)**2
    if front:
        relief=spline([(0,0),(.12,.008),(.23,.012),(.49,.028),(.58,.043),
                       (.65,.132),(.85,.155),(1,.018)],u)
        return front*(.01150+.285*abs(t)**2.8+relief*(1-.68*abs(t)**3)+.195*u**1.5*abs(t)**4)
    return -rear*(.01452+.235*abs(t)**3 + .17*u*(.30+.70*t*t)+.035*sin(pi*u)**4*(1-t*t))


def deck_z(x,t):
    t = abs(t)
    # A shallow crown flows into a raised fender shoulder and a rounded outer rail.
    end_distance=min(x-FRONT,REAR-x)
    roll=lerp(.039,.135,min(1,end_distance/.60))
    roll-=.071*exp(-((x-AXLES[0])/.54)**4)+.023*exp(-((x-AXLES[1])/.54)**4)
    z=(lerp(spline(CROWN,x),belt(x),t*t) + .022*sin(pi*t)**2
       + .041*exp(-((t-.78)/.165)**2)*(1-t**7) - roll*t**12)
    return lerp(z,.663-.008*t*t,max(0,1-(x-FRONT)/.39)**2)


def deck(x,t):
    return (x+end_bias(x,t),(width(x)-.011)*t,deck_z(x,t))


def side(x,u,s):
    z = lerp(deck_z(x,1),bottom(x),u)
    depth = deck_z(x,1)-z
    waist=exp(-((x-.15)/1.26)**4)
    tangent=(width(x)-.011)/max(.35,(deck_z(x,.997)-deck_z(x,1))/.003)
    edge = (.011*exp(-depth*tangent/.011) + .063*(depth/.68)**1.7
            + waist*.036*exp(-((depth-.39)/.19)**2))
    return (x+end_bias(x,1,u),s*(width(x)-edge),z)


def end_point(x,t,u,offset=0):
    sign = -1 if x<0 else 1
    _, shell_y, _ = side(x,u,1)
    return (x+end_bias(x,t,u)+sign*offset,shell_y*t,lerp(deck_z(x,t),bottom(x),u))


def canopy(x,t,offset=0):
    b = spline(GLASS_BASE,x)
    k = max(0,1-(x+1.09)/.60)
    r = max(0,1-(2.31-x)/.76)
    sx = x + (.20*k*k - .21*r*r)*t*t
    y = t*b
    base = deck_z(sx,abs(y)/(width(sx)-.011))
    z = lerp(base,spline(CANOPY,x)-.020*t*t,1-abs(t)**6.7)
    return sx,y+t*offset,z+offset


from functools import lru_cache


@lru_cache(maxsize=12000)
def side_limits(x):
    def at_height(height):
        lo,hi=.45,.997
        for _ in range(17):
            mid=(lo+hi)/2
            if canopy(x,mid)[2]>height: lo=mid
            else: hi=mid
        return (lo+hi)/2
    return at_height(spline(SIDE_UPPER,x)),at_height(spline(SIDE_LOWER,x))


def build(groups, m):
    body, glazing, trim, lamps = [groups[k] for k in ('body','glass','trim','lights')]
    xs = (FRONT, REAR)
    for name,xa,xb in (("Hood",FRONT,-1.05),("Rear deck",2.25,REAR)):
        patch(name,lambda a,b:deck(lerp(xa,xb,a),2*b-1),56,60,m['paint'],body)
    aperture=[(-1.05,0),(-.96,.26),(-.80,.67),(-.61,.79),(.30,.824),
              (1.10,.805),(1.69,.745),(1.99,.50),(2.25,0)]
    for sign in (-1,1):
        def shoulder(a,b):
            x=lerp(-1.05,2.25,a)
            limit=spline(aperture,x)/(width(x)-.011)
            return deck(x,sign*lerp(limit,1,b))
        patch("Body | cabin shoulder",shoulder,132,32,m['paint'],body,sign<0)
    box("Aero undertray",(.01,0,.189),(4.24,1.36,.078),m['rubber'],trim,.030)
    for s, label in ((-1,"L"),(1,"R")):
        # Actual separate door skins. Their shared boundaries follow the sill and rear arch.
        def boundaries(u):
            return [FRONT, -.774-.156*(1-exp(-5*u))+.017*u, .260+.021*sin(pi*u),
                    1.312-.071*u, REAR]
        for n,name in enumerate(("Front wing","Front door","Rear door","Rear quarter")):
            def panel(a,u,n=n):
                u=u**1.25
                cuts=boundaries(u)
                x=lerp(cuts[n],cuts[n+1],a)
                return side(x,u,s)
            patch(label+" | "+name,panel,(105,54,62,115)[n],42,m['paint'],body,s<0)
        for idx in (1,2,3):
            def gap(a,u):
                x=boundaries(u)[idx]+(a-.5)*.0058
                px,y,z=side(x,u,s)
                return px,y+s*.00035,z
            patch(label+" | door shut "+str(idx),gap,2,54,m['gap'],trim,s<0)
            x=boundaries(0)[idx]
            glass_p=canopy(x,s*side_limits(min(max(x,-.91),1.598))[1])
            t_inner=abs(glass_p[1])/(width(x)-.011)
            rail=points(lambda a:deck(x,s*lerp(1,t_inner,a)),19)
            rail.append(glass_p)
            line(label+" | shoulder shut "+str(idx),[(px,y,z+.002) for px,y,z in rail],.0025,m['gap'],trim)
        if s>0:
            def charge_port(a):
                th=2*pi*a
                signed=lambda v: (1 if v>=0 else -1)*abs(v)**.44
                xp=1.97+.126*signed(cos(th))
                height=.823+.061*signed(sin(th))
                upper=deck_z(xp,1)
                if height>upper:
                    lo,hi=.78,1
                    for _ in range(15):
                        t=(lo+hi)/2
                        if deck_z(xp,t)>height: lo=t
                        else: hi=t
                    p=deck(xp,s*(lo+hi)/2)
                else:
                    p=side(xp,(upper-height)/(upper-bottom(xp)),s)
                return p[0],p[1]+.0008,p[2]
            line("Rear right | charge flap",points(charge_port,88)[:-1],.0026,m['gap'],trim,True)
        # A sill flange and wheel-well return prevent daylight through the arches.
        def liner(a,b):
            x=lerp(*xs,a)
            p=side(x,1,s)
            return (p[0],lerp(p[1],s*.671,b),p[2]-.007*sin(pi*b))
        patch(label+" | wheel housing returns",liner,272,4,m['rubber'],trim,s>0)
        for axle in AXLES:
            def arch(a):
                angle=lerp(-.05,pi+.05,a)
                x=axle+ARCH_R*cos(angle)
                return x,side(x,1,s)[1],WHEEL_Z+ARCH_R*sin(angle)
            line(label+" | rolled arch hem",points(arch),.0016,m['paint'],body)
            def well(a,b):
                th=pi*a
                return axle+(ARCH_R+.004)*cos(th),s*lerp(.928,.64,b),WHEEL_Z+(ARCH_R+.004)*sin(th)
            patch(label+" | inner arch",well,64,3,m['rubber'],trim,s<0)
        def rocker(a,v):
            x=lerp(-1.10,1.086,a)
            taper=sin(pi*a)**.55
            return (x,s*(width(x)-.036 + .012*sin(pi*v)*taper),
                    .205 + (.035*v-.033*(1-v))*taper)
        patch(label+" | graphite rocker",rocker,88,5,m['trim'],trim,s>0)
        for x in (.041,1.018):
            px,y,z=side(x,.195,s)
            box(label+" | flush handle pocket",(px,y,z),(.151,.008,.023),
                m['gap'],trim,.004)
            box(label+" | flush handle",(px,y+s*.003,z+.001),(.139,.008,.015),
                m['paint'],trim,.004)
        px,y,z=side(-.955,.39,s)
        box(label+" | fender sensor",(px,y+s*.005,z),(.061,.016,.123),
            m['trim'],trim,.008)
        box(label+" | fender indicator",(px-.001,y+s*.015,z+.028),(.039,.004,.007),
            m['alloy'],trim,.002)
        def lower_quarter(a,v):
            xp=lerp(1.918,REAR,a)
            h=lerp(1-.31*a**.7,1,v)
            px,py,pz=side(xp,h,s)
            return px,py+s*.003,pz
        patch(label+" | rear bumper return",lower_quarter,38,9,m['trim'],trim,s<0)
        # Oval cap, inclined mirror glass and swept stalk of the frameless mirror.
        line(label+" | mirror arm",[(-.654,s*.828,.926),(-.615,s*.923,.944),
                                    (-.581,s*.998,.981)],.019,m['trim'],trim)
        def mirror_shell(a,v):
            th=2*pi*a
            # v is measured rearwards from the pointed leading end.
            r=sin(v*pi*.54)**.71
            return (-.718+.210*v+.007*cos(th)*v,
                    s*(1.007+.084*r*cos(th)),.999+.046*r*sin(th)+.014*sin(pi*v))
        shell=patch(label+" | aero mirror",mirror_shell,64,28,m['trim'],trim,s>0)
        shell.data.materials.append(m['rimdark'])
        for face in shell.data.polygons:
            if face.center.z>1.007: face.material_index=1
        patch(label+" | mirror glass",lambda a,v:(-.506+.006*v*cos(2*pi*a),
              s*(1.007+.079*v*cos(2*pi*a)),.999+.041*v*sin(2*pi*a)),
              64,8,m['mirror'],trim,s>0)

    for x,name in ((FRONT,"Front"),(REAR,"Rear")):
        face=patch(name+" | bumper",lambda a,u: end_point(x,2*a-1,u),100,48,m['paint'],body,x>0)
        face.data.materials.append(m['trim'])
        for p in face.data.polygons:
            i,j=divmod(p.index,48)
            t=abs(2*(i+.5)/100-1)
            u=(j+.5)/48
            if x<0 and u>.568 and t<.91 or x>0 and u>.66 and t<.91:
                p.material_index=1
        def lower(a,v):
            t=lerp(-1,1,a)
            return end_point(x,t,lerp(.88-.10*(1-abs(t))**2,1,v),.004)
        patch(name+" | lower blade",lower,76,6,m['trim'],trim,x>0)
        for s in (-1,1):
            # Dark blade turns down around each end of the full-width light signature.
            def blade(a,v):
                u=lerp(.012,.965,a)
                center=.956-.123*(u**1.25) if x<0 else .942+.024*u
                span=.020+.054*u*u
                return end_point(x,s*(center+lerp(-span,span,v)),u,.004)
            patch(name+" | corner blade",blade,56,8,m['trim'],trim,(s>0)==(x<0))
        def band(a,v):
            t=lerp(-.965,.965,a)
            u=.116+.041*(1-t*t)
            return end_point(x,t,u+(v-.5)*.124,.007)
        patch(name+" | full-width lamp housing",band,120,6,m['lampglass'],lamps,x>0)
        def light(a):
            t=lerp(-.956,.956,a)
            return end_point(x,t,.060+.041*(1-t*t),.012)
        line(name+" | light signature",points(light,132),.0065 if x<0 else .008,
             m['drl'] if x<0 else m['tail'],lamps)
        for s in (-1,1):
            def return_led(a):
                t=.956-.095*a**1.25 if x<0 else .944+.023*a
                return end_point(x,s*t,.005+.69*a,.013)
            line(name+" | lamp return",points(return_led,21),.004,
                 m['drl'] if x<0 else m['tail'],lamps)
        def recess(a,v):
            span=lerp(.91,.86,v) if x<0 else .89
            t=lerp(-span,span,a)
            top=.565+.025*(abs(t)/span)**2 if x<0 else .62-.15*(abs(t)/span)**2
            return end_point(x,t,lerp(top,.977,v),.006)
        patch(name+" | recessed valance",recess,90,12,m['trim'],trim,x>0)
        if x<0:
            for j in range(-8,9):
                t=j*.068
                p=end_point(x,t,.84,.019)
                box("Front | grille divider",(p[0],p[1],.312),(.021,.010,.104),m['trim'],trim,.003)
            line("Front | lower lip",points(lambda a:end_point(x,(2*a-1)*.967,.982,.012),90),
                 .011,m['blackchrome'],trim)
            for s in (-1,1):
                def vane(a,v):
                    outer=lerp(.904,.838,v)
                    inner=lerp(.747,.432,v)
                    t=s*lerp(inner,outer,a)
                    return end_point(x,t,lerp(.60,.966,v),.011+.051*sin(pi*a)*sin(pi*v))
                patch("Front | sculpted air curtain",vane,18,22,m['blackchrome'],trim,s<0)
                for j in range(6):
                    t=s*(.609+j*.053)
                    def optic(a,v):
                        ty=t+s*(a-.5)*.033
                        mid=.154+.041*(1-ty*ty)
                        return end_point(x,ty,mid+(v-.5)*.045,.012+.002*sin(pi*a))
                    patch("Front | matrix optic",optic,8,6,m['mirror'],lamps,s<0)
                    line("Front | matrix core",points(lambda a,j=j:optic(a,.52),10),.0033,m['lowbeam'],lamps)
    # Narrow hood channels fade into the cowl, as on the E29.
    for s in (-1,1):
        def bonnet(a,v=.5):
            x=lerp(FRONT,-.90,a)
            width_t=.032*(1-a**1.8)+.006
            t=s*(lerp(.952,.842,a**1.4)+(v-.5)*width_t)
            px,y,z=deck(x,t)
            return px,y,z+.0025
        patch("Hood | swept black fender channel",bonnet,90,6,m['gap'],trim,s<0)
        line("Hood | fender position lamp",points(lambda a:bonnet(.012+.115*a),18),.007,m['drl'],lamps)
    def hood_joint(a):
        t=lerp(-.949,.949,a)
        p=deck(-2.305+.052*t*t,t)
        return p[0],p[1],p[2]+.001
    line("Hood | transverse shut line",points(hood_joint),.0022,m['gap'],trim)
    def spoiler(a):
        t=lerp(-.914,.914,a)
        p=deck(2.317+.071*(1-t*t),t)
        return p[0],p[1],p[2]+.002
    line("Hatch | retractable spoiler joint",points(spoiler),.003,m['gap'],trim)
    # Four inset silver blades make up the nose emblem; all are editable geometry.
    def emblem_vertex(x,y):
        px,py,pz=deck(x,y/width(x))
        return px,py,pz+.005
    for s in (-1,1):
        for f in (-1,1):
            outline=[(-2.37,s*.005),(-2.37+f*.030,s*.044),
                     (-2.37+f*.031,s*.068),(-2.37+f*.006,s*.035)]
            mesh("Hood | emblem blade",[emblem_vertex(x,y) for x,y in outline],
                 [(0,1,2,3)],m['badge'],trim,False)

    def glass_edge(x,requested,rail):
        if SIDE_UPPER[0][0] <= x <= SIDE_UPPER[-1][0]:
            return min(requested,side_limits(x)[0]-rail)
        return requested
    panes=[("Windshield",-1.082,-.31,lambda t:glass_edge(lerp(-1.082,-.31,t),lerp(.971,.755,t),.042),m['glass']),
           ("Panoramic glass roof",-.245,.925,lambda t:glass_edge(lerp(-.245,.925,t),.756,.073),m['roofglass']),
           ("Hatch glass",.941,2.277,lambda t:glass_edge(lerp(.941,2.277,t),lerp(.744,.924,t),.076),m['glass'])]
    # Build the painted frame around real apertures so that the cockpit stays accessible.
    side_start,side_end=SIDE_UPPER[0][0],SIDE_UPPER[-1][0]
    cuts=sorted({-1.09,2.31,side_start,side_end,*[p[j] for p in panes for j in (1,2)]})
    for xa,xb in zip(cuts,cuts[1:]):
        mid=(xa+xb)/2
        p=next((p for p in panes if p[1]<mid<p[2]),None)
        side_open=side_start<mid<side_end
        for sign in (-1,1):
            def rail(a,v):
                x=lerp(xa,xb,a)
                inner=p[3]((x-p[1])/(p[2]-p[1])) if p else 0
                outer=side_limits(x)[0] if side_open else 1
                return canopy(x,sign*lerp(inner,outer,v))
            a_pillar=p and p[0]=="Windshield" and side_open
            patch("Cabin | A pillar" if a_pillar else "Cabin | painted roof frame",rail,
                  max(3,int((xb-xa)*65)),20,m['frit'] if a_pillar else m['paint'],body,sign<0)
            if side_open:
                patch("Cabin | glazing sill",lambda a,v:canopy(lerp(xa,xb,a),sign*lerp(side_limits(lerp(xa,xb,a))[1],1,v)),
                      max(3,int((xb-xa)*65)),3,m['paint'],body,sign<0)
    def pane(name,xa,xb,edge,mat):
        def surface(a,v):
            x=lerp(xa,xb,a)
            return canopy(x,(2*v-1)*edge(a),.0032)
        patch(name,surface,58,48,mat,glazing)
        rim=(points(lambda t:surface(0,t),40)+points(lambda t:surface(t,1),54)
             +points(lambda t:surface(1,1-t),40)+points(lambda t:surface(1-t,0),54))
        line(name+" | bonded seal",rim,.0040,m['gap'],glazing,True)
    for spec in panes:
        pane(*spec)
    for s,label in ((-1,"L"),(1,"R")):
        def window(x,v):
            return canopy(x,s*lerp(*side_limits(x),v),.0044)
        def sidepane(a,v):
            return window(lerp(side_start,side_end,a),v)
        patch(label+" | side glass",sidepane,132,18,m['sideglass'],glazing,s<0)
        edge_points=(points(lambda t:sidepane(t,0),108)+points(lambda t:sidepane(1-t,1),108))
        line(label+" | window surround",edge_points,.008,m['trim'],glazing,True)
        def post(a,v):
            x=lerp(.17,.253,a)+.073*v
            p=window(x,v)
            return p[0],p[1]+s*.002,p[2]+.002
        patch(label+" | black B pillar",post,6,16,m['frit'],glazing,s<0)
        def quarter(a,v):
            x=lerp(1.126,1.151,a)+.065*v
            p=window(x,v)
            return p[0],p[1]+s*.002,p[2]+.002
        patch(label+" | quarter glass divider",quarter,3,12,m['frit'],glazing,s<0)
