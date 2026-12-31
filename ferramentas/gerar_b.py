"""Gera a versão 2D (b/index.html) a partir da 3D com modelos de artistas (a/index.html).
A 2D usa a mesma arte, mas com câmera parada, cena em tela cheia, caixas por cima da cena e pilha densa de objetos.
Uso: python ferramentas/gerar_b.py   (na pasta do projeto)"""
import re,subprocess,sys,json
a=open('a/index.html',encoding='utf-8').read()
def rep(x,y,n=1):
    global a
    assert a.count(x)==n,(a.count(x),x[:90])
    a=a.replace(x,y)
rep("<title>Tudo no Lugar (3D com modelos de artistas)</title>","<title>Tudo no Lugar (2D)</title>")
# o progresso é o mesmo da versão 3D (mesma chave de gravação)
rep("const PACK={r:['models/rest/','.gltf'],f:['models/furn/','.gltf'],k:['models/kenney/','.glb']}","const PACK={r:['../a/models/rest/','.gltf'],f:['../a/models/furn/','.gltf'],k:['../a/models/kenney/','.glb']}")
# sem móvel na frente tampando a vista: a câmera não gira
a,n=re.subn(r",\s*\['(?:r/fridge_B|r/oven|k/bookcase\w+)'[^\]]*\]","",a);assert n==6,n
# cenário com cor (como na referência), mas ainda atrás dos objetos
rep("{const pale=!o.flat;","{const pale=false;")
rep("gl_FragColor.rgb,'+(pale?'.2':'.42')+');","gl_FragColor.rgb,'+(pale?'.2':'.66')+');")
rep("vec3(1.,.965,.905),'+(pale?'.38':'.3')+');","vec3(1.,.965,.905),'+(pale?'.38':'.14')+');")
rep("OLS=new T.MeshBasicMaterial({color:lin('#b5a092'),side:T.BackSide})","OLS=new T.MeshBasicMaterial({color:lin('#7d6555'),side:T.BackSide})")
rep("position+onormal*0.012;","position+onormal*0.016;")
# câmera parada, de perto, com o cômodo cortado pela tela
i=a.index("function camFree(){");j=a.index("$('camBtn').onclick",i);j=a.index("\n",j)
a=a[:i]+"""function camFree(){return false}
/* Vista fixa da 2D: de perto, cômodo cortado pelas bordas, centro um pouco abaixo do meio (as caixas ficam por cima, no alto). */
function view2d(){const as=Math.min(innerWidth,520)/innerHeight,zoom=1.9,S=Math.max(5.35/as,4.4),W=S*as/zoom,Hh=S/zoom,yaw=.78,pitch=.8,g=Hh*.2/Math.sin(pitch);return{yaw,pitch,zoom,W,Hh,tx:-Math.sin(yaw)*g,tz:-Math.cos(yaw)*g}}
function camPreset(){const v=view2d();E.yaw=v.yaw;E.pitch=v.pitch;E.zoom=v.zoom;E.tx=v.tx;E.tz=v.tz}"""+a[j:]
rep("if(moved>8){E.yaw-=dx*.009;","if(false){E.yaw-=dx*.009;")
rep("ptrs.size===0&&moved<=8&&","ptrs.size===0&&moved<=24&&")
rep("tween(1400,p=>{E.yaw=.78+1.5*(1-p);camUpdate()});","camPreset();camUpdate();")
# objetos só na parte da cena que aparece na tela, e em pilha densa
rep("open=all,kp={};","V2=view2d(),open=all.filter(c=>{const dx=c.x-V2.tx,dz=c.z-V2.tz,sx=dx*Math.cos(V2.yaw)-dz*Math.sin(V2.yaw),sy=-(dx*Math.sin(V2.yaw)+dz*Math.cos(V2.yaw))*Math.sin(V2.pitch)+(c.h-.4)*Math.cos(V2.pitch);return Math.abs(sx)<V2.W*.82&&sy>-V2.Hh*.66&&sy<V2.Hh*.32}),kp={};")
rep("      if(r()<.2){const hz=r()<.5,","      if(false){const hz=r()<.5,")
rep("if(!ok&&a&&r()<.22)for(","if(false)for(")
rep("Math.hypot(p[0]-x,p[1]-z)<1.5)","Math.hypot(p[0]-x,p[1]-z)<1.0)")
rep("ok=room2(x,z,2)}","ok=room2(x,z,4)}")
rep("return spawnPhys(k,clamp(x,-3,3),","return spawnPhys(k,clamp(x,-3.2,3.2),")
rep("clamp(z,-3,3),r,world);","clamp(z,-3.2,3.2),r,world);")
rep("TS[k]=Math.min(.82,Math.max(.52,.45+.8*REAL[k]))","TS[k]=Math.min(.95,Math.max(.6,.52+.9*REAL[k]))")
rep("let n=3*Math.round((30+room*6+j*5)/3)+(j===7?10:0);if(first)n=18;","let n=3*Math.round((42+room*6+j*6)/3)+(j===7?10:0);if(first)n=24;")
rep("tip.textContent=L.id==='0-0'?'Cada caixa mostra o objeto que quer, em qualquer cor. Toque neles. Arraste para girar.':","tip.textContent=L.id==='0-0'?'Cada caixa mostra o objeto que quer, em qualquer cor. Toque neles.':")
# a câmera da 2D nunca se mexe: nem na ajuda "Achar", nem no fim da fase
rep("    tween(450,p=>{E.yaw=y0+d*p;camUpdate()});","")
rep("let dr=(y0+d-Math.PI/2)-ry0;","let dr=(y0-Math.PI/2)-ry0;")
rep("E.yaw=y0+d*e;cat.rotation.y","cat.rotation.y")
rep("E.zoom=z0+(1.9-z0)*e;E.tx=tx0+(cat.position.x*.8-tx0)*e;E.tz=tz0+(cat.position.z*.8-tz0)*e;camUpdate();","E.dirty=true;")
rep("}else tween(1500,p=>{E.yaw=y0+1.2*p;camUpdate()});","}")
rep("'+(camFree()?'Arraste para girar e inclinar, dois dedos para aproximar.':'Arraste para girar.')+'</p>","Toque nos objetos que as caixas pedem.</p>")
import time as _t
a,_n=re.subn(r"const VERSAO='\d+'","const VERSAO='"+_t.strftime('%Y%m%d%H%M')+"'",a);assert _n==1
# cena em tela cheia, com as caixas e os botões por cima
rep(".screen.on{display:flex}",".screen.on{display:flex}\n#stage{position:absolute!important;inset:0;border-radius:0!important;z-index:0}#stage::before{display:none}\n#play>.top,#boxrow,#shelf,.boosts{position:relative;z-index:1}.boosts{margin-top:auto}#camBtn{display:none}\n#tip{bottom:calc(92px + env(safe-area-inset-bottom))!important}\n.top .name,.top .meter{text-shadow:0 1px 0 #fff8,0 0 6px #fff}")
js=a[a.rindex("<script>")+8:a.rindex("</script>")];open('c.js','w',encoding='utf-8').write(js)
r=subprocess.run(['node','--check','c.js'],capture_output=True,text=True);print(r.returncode,r.stderr[:300])
if r.returncode:sys.exit(1)
open('b/index.html','w',encoding='utf-8').write(a)
json.dump({"name":"Tudo no Lugar","short_name":"Tudo no Lugar","start_url":"./","scope":"./","display":"fullscreen","orientation":"portrait","background_color":"#ffe9c2","theme_color":"#ffe9c2",
  "icons":[{"src":"../icone-180.png","sizes":"180x180","type":"image/png"},{"src":"../icone-512.png","sizes":"512x512","type":"image/png"}]},open('b/app.webmanifest','w',encoding='utf-8'),ensure_ascii=False)
