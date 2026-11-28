"""Four forked spokes traced from the E29 silver-car press photography."""
from math import cos, pi, sin
from geometry import bevel, box, collection, mesh, wheel_lathe
from body import AXLES, WHEEL_Z


def build(parent,m):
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
            lathe("diamond cut outer lip",[(.254,d+.0082),(.259,d+.005),(.261,d+.002),
                                          (.259,d+.011),(.254,d+.012)],m['alloy'])
            lathe("ventilated brake disc",[(.055,d-.060),(.199,d-.060),(.204,d-.052),
                                          (.204,d-.047),(.055,d-.047)],m['rotor'])
            for rad in (.137,.163,.191):
                lathe("disc scoring",[(rad-.0007,d-.0465),(rad+.0007,d-.0465),
                                      (rad,d-.046)],m['brushed'],72)
            # Small perforations distributed in staggered arcs across the rotor face.
            verts,faces=[],[]
            for k in range(22):
                for j,rad in enumerate((.146,.166,.187)):
                    a=2*pi*k/22+j*.09
                    xx,zz=axle+rad*cos(a),WHEEL_Z+rad*sin(a)
                    start=len(verts)
                    for n in range(7):
                        h=2*pi*n/7
                        verts.append((xx+.0029*cos(h),cy+side*(d-.045),zz+.0029*sin(h)))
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
                    blade=[(.009,-.014),(.121,-.016),(.231,.093),
                           (.226,.119),(.212,.130),(.119,.026),(.009,.015)]
                    blade=[(r,t*hand) for r,t in blade]
                    spoke("bifurcated forged spoke",blade,a,d+.013,.035,m['rimdark'])
                    face=[(.124,.001),(.128,-.004),(.230,.097),(.222,.115),(.128,.018)]
                    spoke("machined face",[(r,t*hand) for r,t in face],a,d+.015,.002,m['alloy'])
            lathe("hub and cap",[(.001,d-.027),(.056,d-.027),(.058,d+.001),
                                (.051,d+.009),(.001,d+.009)],m['blackchrome'])
            for obj in set(group.objects)-tire_parts:
                for vertex in obj.data.vertices:
                    if obj.location.length_squared:
                        vertex.co.x*=1.052
                        vertex.co.z*=1.052
                    else:
                        vertex.co.x=axle+(vertex.co.x-axle)*1.052
                        vertex.co.z=WHEEL_Z+(vertex.co.z-WHEEL_Z)*1.052
            box(name+" | centre bridge",(axle,cy+side*(d+.019),WHEEL_Z),
                (.22,.006,.028),m['blackchrome'],group,.003)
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
