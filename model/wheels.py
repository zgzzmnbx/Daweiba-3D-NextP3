"""Selectable E29 forged forks and four-blade white aero wheels."""
from math import cos, pi, sin
from geometry import bevel, box, collection, mesh, wheel_lathe
from body import AXLES, WHEEL_Z


def select_style(scene, style):
    scene["轮毂样式"]=("stock","cross").index(style)
    scene.update_tag()
    import bpy
    bpy.context.view_layer.update()


def variant(obj, scene, style):
    value=("stock","cross").index(style)
    obj["wheel_style"]=style
    for flag in ("hide_render","hide_viewport"):
        driver=obj.driver_add(flag).driver
        choice=driver.variables.new()
        choice.name="choice"
        choice.type='SINGLE_PROP'
        choice.targets[0].id_type='SCENE'
        choice.targets[0].id=scene
        choice.targets[0].data_path='["轮毂样式"]'
        driver.expression=f"choice != {value}"


def cross_wheel(name,center,side,d,group,m):
    """Build the wide diagonal faces, dark cardinal ribs and recessed barrel."""
    cx,cy,cz=center
    def blade(label,angle,outline,depth,thickness,mat):
        verts=[]
        for back in (thickness,0):
            for r,t in outline:
                verts.append((cx+r*cos(angle)-t*sin(angle),cy+side*(d+depth-back+.008*r/.264),
                              cz+r*sin(angle)+t*cos(angle)))
        n=len(outline)
        faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        if side>0: faces=[f[::-1] for f in faces]
        obj=mesh(name+" | "+label,verts,faces,mat,group,False)
        bevel(obj,.0015,2)
    wheel_lathe(name+" | black aero lip",center,side,[(.251,d+.005),(.264,d+.003),
                (.269,d+.007),(.267,d+.012),(.255,d+.012)],m['rimdark'],group,112)
    wheel_lathe(name+" | shadow barrel",center,side,[(.192,d-.083),(.260,d-.085),
                (.260,d-.080),(.192,d-.078)],m['gap'],group,100)
    wheel_lathe(name+" | inset silver hub",center,side,[(.001,d+.008),(.050,d+.008),
                (.047,d+.016),(.001,d+.016)],m['wheelroot'],group,80)
    for arm in range(4):
        axis=pi/2*arm
        blade("machined rib tip",axis,[(.251,-.024),(.257,-.024),(.257,.024),(.251,.024)],
              .009,.004,m['wheelroot'])
        for sign in (-1,1):
            rib=[(.028,.019),(.259,.014),(.261,.009),(.032,.008)]
            blade("black cardinal rib",axis,[(r,t*sign) for r,t in rib],.001,.026,m['rimdark'])
        angle=axis+pi/4
        blade("aero paddle backing",angle,[(.012,-.016),(.082,-.056),(.248,-.068),(.262,-.027),
              (.262,.024),(.250,.060),(.084,.051),(.014,.016)],-.004,.030,m['rimdark'])
        blade("porcelain cross face",angle,[(.086,-.046),(.244,-.061),(.255,-.036),(.261,0),
              (.255,.034),(.247,.058),(.086,.047)],.012,.005,m['wheelwhite'])
        blade("polished root facet",angle,[(.026,-.013),(.080,-.045),(.082,-.044),(.082,.045),
              (.078,.045),(.027,.015)],.009,.005,m['wheelroot'])


def build(parent,m):
    import bpy
    scene=bpy.context.scene
    scene["轮毂样式"]=0
    scene.id_properties_ui("轮毂样式").update(min=0,max=1,description="0 原款分叉轮毂 · 1 白色十字轮毂")
    for ax, axle in enumerate(AXLES):
        tire_width = (.245,.275)[ax]
        half = tire_width/2
        for side in (-1,1):
            name = ("Front","Rear")[ax]+" "+("left" if side<0 else "right")
            group=collection(name,parent)
            cy=side*(.962-half)
            center=(axle,cy,WHEEL_Z)
            def lathe(label,profile,mat,n=84):
                return wheel_lathe(name+" | "+label,center,side,profile,mat,group,n)
            d=half
            tread=[(.255,-d+.009),(.313,-d+.001),(.338,-d+.009),
                   (.349,-d+.020),(.355,-d+.034),(.355,d-.034),
                   (.348,d-.017),(.330,d-.005),(.304,d+.001),(.272,d+.001),(.253,d-.003)]
            tread=[(r+.011*max(0,(r-.256)/(.355-.256)),z) for r,z in tread]
            lathe("245 tire" if ax==0 else "275 tire",tread,m['rubber'],112)
            for rad in (.279,.283,.324):
                dep=d+(.0016 if rad<.31 else -.0023)
                lathe("sidewall bead",[(rad-.0008,dep),(rad,dep+.0012),(rad+.001,dep)],m['tirelip'])
            for dep in (-.058,-.021,.021,.058):
                lathe("circumferential channel",[(.365,dep-.002),(.366,dep-.0015),
                                                 (.366,dep+.0015),(.365,dep+.002)],m['gap'])
            tread_verts,tread_faces=[],[]
            for k in range(84):
                for shoulder in (-1,1):
                    a=2*pi*k/84
                    start=len(tread_verts)
                    for angle,depth,rad in ((a,d-.009,.348),(a+.016,d-.014,.354),
                                           (a+.047,d-.038,.3661),(a+.033,d-.04,.3661)):
                        tread_verts.append((axle+rad*cos(angle),cy+side*shoulder*depth,WHEEL_Z+rad*sin(angle)))
                    tread_faces.append(tuple(range(start,start+4)))
            mesh(name+" | tread shoulder sipes",tread_verts,tread_faces,m['gap'],group,False)
            tire_parts=set(group.objects)
            lathe("wheel barrel",[(.224,-d+.025),(.256,-d+.025),(.262,d+.002),
                                  (.254,d+.008),(.245,d+.005),(.239,d-.016)],m['rimdark'])
            lathe("diamond cut outer lip",[(.256,d+.007),(.262,d+.006),(.262,d+.010),
                                          (.259,d+.013),(.256,d+.013)],m['alloy'],112)
            lathe("ventilated brake disc",[(.055,d-.060),(.199,d-.060),(.204,d-.052),
                                          (.204,d-.047),(.055,d-.047)],m['rotor'])
            for rad in (.146,.184):
                lathe("disc scoring",[(rad-.00035,d-.0465),(rad+.00035,d-.0465),
                                      (rad,d-.046)],m['rotor'],84)
            # Small perforations distributed in staggered arcs across the rotor face.
            verts,faces=[],[]
            for k in range(19):
                for j,rad in enumerate((.146,.166,.187)):
                    a=2*pi*k/22+j*.09
                    xx,zz=axle+rad*cos(a),WHEEL_Z+rad*sin(a)
                    start=len(verts)
                    for n in range(7):
                        h=2*pi*n/7
                        verts.append((xx+.0042*cos(h),cy+side*(d-.043),zz+.0042*sin(h)))
                    faces.append(tuple(range(start,start+7)))
            mesh(name+" | rotor perforations",verts,faces,m['gap'],group,False)
            caliper=box(name+" | ochre caliper",(axle-.154,cy+side*(d-.058),WHEEL_Z+.012),
                        (.071,.061,.235),m['caliper'],group,.023)
            caliper.rotation_euler.y=-.16
            def spoke(label,outline,angle,front,depth,mat):
                verts=[]
                for offset in (front-depth,front):
                    for rad,tangent in outline:
                        x=rad*cos(angle)-tangent*sin(angle)
                        z=rad*sin(angle)+tangent*cos(angle)
                        verts.append((axle+x,cy+side*(offset-.019*(1-rad/.26)),WHEEL_Z+z))
                count=len(outline)
                faces=[tuple(reversed(range(count))),tuple(range(count,2*count))]
                faces.extend((i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count))
                if side>0: faces=[f[::-1] for f in faces]
                obj=mesh(name+" | "+label,verts,faces,mat,group,False)
                bevel(obj,.0016,2)
            for k in range(4):
                a=pi/2+2*pi*k/4
                for hand in (-1,1):
                    # Coordinates read from the front-on wheel photograph. The silver
                    # facet starts outside the hub; the fork throat stays open and dark.
                    blade=[(.023,.002),(.133,.009),(.231,.100),(.226,.124),
                           (.213,.136),(.126,.031),(.054,.023),(.023,.038)]
                    blade=[(r,t*hand) for r,t in blade]
                    spoke("deep forged fork",blade,a,d+.013,.046,m['rimdark'])
                    face=[(.129,.014),(.139,.013),(.234,.103),(.225,.123),(.132,.034)]
                    spoke("milled fork edge",[(r,t*hand) for r,t in face],a,d+.016,.002,m['alloy'])
                spoke("forged centre arm",[(.013,-.020),(.141,-.015),(.146,0),
                      (.141,.015),(.013,.020)],a,d+.011,.035,m['rimdark'])
                spoke("rim indexing land",[(.244,-.021),(.255,-.032),(.260,-.030),
                      (.260,.030),(.255,.032),(.244,.021)],a,d+.012,.007,m['rimdark'])
            lathe("hub and cap",[(.001,d-.022),(.047,d-.022),(.048,d+.002),
                                (.043,d+.014),(.001,d+.014)],m['rimdark'])
            # Five recessed lug sockets share one mesh. Each has a bevel and a dark floor.
            sockets,facets=[],[]
            for k in range(5):
                angle=2*pi*k/5+pi/2
                cx,cz=axle+.054*cos(angle),WHEEL_Z+.054*sin(angle)
                start=len(sockets)
                for radius,level in ((.012,d-.010),(.011,d+.004),(.007,d+.005),(.006,d-.002)):
                    for j in range(6):
                        th=j*pi/3+angle
                        sockets.append((cx+radius*cos(th),cy+side*level,cz+radius*sin(th)))
                for row in range(3):
                    for j in range(6):
                        a=start+row*6+j; b=start+row*6+(j+1)%6
                        facets.append((a,b,b+6,a+6))
                facets.append(tuple(range(start+18,start+24)))
            mesh(name+" | lug sockets",sockets,facets,m['gunmetal'],group,False)
            valve=box(name+" | valve stem",(axle+.176,cy+side*(d+.006),WHEEL_Z-.172),
                      (.012,.020,.021),m['rubber'],group,.003)
            valve.rotation_euler.y=-.75
            for obj in set(group.objects)-tire_parts:
                for vertex in obj.data.vertices:
                    if obj.location.length_squared:
                        vertex.co.x*=1.052
                        vertex.co.z*=1.052
                    else:
                        vertex.co.x=axle+(vertex.co.x-axle)*1.052
                        vertex.co.z=WHEEL_Z+(vertex.co.z-WHEEL_Z)*1.052
            box(name+" | centre bridge",(axle,cy+side*(d+.019),WHEEL_Z),
                (.246,.006,.020),m['rimdark'],group,.003)
            import bpy
            from mathutils import Matrix
            lettering=bpy.data.curves.new("Wheel centre signature",'FONT')
            lettering.body="X P E N G"
            lettering.align_x='CENTER'
            lettering.align_y='CENTER'
            lettering.size=.013
            badge=bpy.data.objects.new(name+" | hub signature",lettering)
            group.objects.link(badge)
            badge.location=(axle,cy+side*(d+.023),WHEEL_Z)
            badge.rotation_euler=Matrix(((-side,0,0),(0,0,side),(0,1,0))).to_euler()
            lettering.materials.append(m['alloy'])
            size_mark=bpy.data.curves.new("Moulded tire size",'FONT')
            size_mark.body=("245/40 R21","275/35 R21")[ax]
            size_mark.align_x='CENTER'
            size_mark.align_y='CENTER'
            size_mark.size=.017
            size_mark.extrude=.00035
            stamp=bpy.data.objects.new(name+" | tire size",size_mark)
            group.objects.link(stamp)
            stamp.location=(axle,cy+side*(d+.0016),WHEEL_Z+.304)
            stamp.rotation_euler=badge.rotation_euler
            size_mark.materials.append(m['tirelip'])
            for obj in group.objects:
                if any(part in obj.name for part in ("deep forged fork","milled fork edge","forged centre arm",
                                                     "rim indexing land","diamond cut outer lip","lug sockets",
                                                     "hub and cap","valve stem")):
                    variant(obj,scene,"stock")
            cross=collection(name+" | 白色十字",group)
            cross_wheel(name,center,side,d,cross,m)
            for obj in cross.objects: variant(obj,scene,"cross")
